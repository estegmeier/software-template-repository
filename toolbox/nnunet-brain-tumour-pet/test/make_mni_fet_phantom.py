#!/usr/bin/env python3
"""Generate a synthetic static 18F-FET PET brain series from the MNI ICBM152 template.

Anatomy comes from the MNI ICBM152 2009c nonlinear symmetric template (grey
matter, white matter and CSF probability maps, brain mask, T1 for the head);
it is a population average of 152 adult MRI scans and identifies nobody. Uptake follows a
static FET scan (20-40 min p.i.), relative to mean healthy brain:

- grey matter 1.15, white matter 0.85, CSF 0.3, skull and soft tissue 0.2-0.65,
- venous sinuses at blood-pool level 1.7 (a known FET false-positive site),
- an irregular main lesion with heterogeneous rim uptake and a necrotic core,
- a small, irregular cortical lesion,
- 5 mm FWHM resolution, resampling to the Task169 grid, correlated noise.

Writes the series in the EUCAIM CDM/FS layout and, optionally, a ground-truth
file (`truth.npz`: 1 = main lesion uptake, 2 = small lesion, 3 = necrotic
core, 9 = venous sinus).

    python make_mni_fet_phantom.py --mni-zip mni_icbm152_nlin_sym_09c_nifti.zip \
        --output-dir input/ [--truth truth.npz]

Download the template from
https://www.bic.mni.mcgill.ca/~vfonov/icbm/2009/mni_icbm152_nlin_sym_09c_nifti.zip
(SHA-256 checked on load). Its copyright notice travels with every generated
instance in ImageComments; every instance also sets Synthetic Data (0008,001C)
to YES and names this script as Synthesizing Equipment.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import uuid
import zipfile
from pathlib import Path

import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian

MNI_ZIP_SHA256 = "ed981b4611ddd797a22f539035979723ecb1badebd06dcd85df149b5ef00890d"
MNI_PREFIX = "mni_icbm152_nlin_sym_09c/mni_icbm152_"
PET_IMAGE_STORAGE = "1.2.840.10008.5.1.4.1.1.128"
SHAPE = (63, 192, 192)  # z, y, x on the Task169 grid
SPACING = (2.425, 1.25, 1.25)  # mm
CENTRE_LPS = (6.0, 18.0, 0.0)  # z, y, x in DICOM patient coordinates (MNI x, y flipped)
FWHM_MM = 5.0
BACKGROUND_BQML = 3000.0  # mean healthy brain, roughly SUV 1.1 for 200 MBq / 75 kg
PATIENT_ID = "SYNTH-FET-002"


# --- template --------------------------------------------------------------

def read_nifti(archive: zipfile.ZipFile, name: str) -> tuple[np.ndarray, np.ndarray]:
    """Return a NIfTI-1 volume as (z, y, x) float array and its voxel-to-MNI offset."""
    raw = archive.read(MNI_PREFIX + name + ".nii")
    dims = struct.unpack("<8h", raw[40:56])
    datatype = struct.unpack("<h", raw[70:72])[0]
    offset = int(struct.unpack("<f", raw[108:112])[0])
    slope, inter = struct.unpack("<2f", raw[112:120])
    srow = np.array([struct.unpack("<4f", raw[280 + 16 * i:296 + 16 * i]) for i in range(3)])
    if dims[0] != 3 or not np.allclose(srow[:, :3], np.eye(3)):
        raise SystemExit(f"{name}: unexpected NIfTI geometry")
    dtype = {2: np.uint8, 4: np.int16, 16: np.float32}[datatype]
    nx, ny, nz = dims[1:4]
    data = np.frombuffer(raw, dtype=dtype, count=nx * ny * nz, offset=offset).reshape((nz, ny, nx))
    data = data.astype(np.float32) * (slope or 1.0) + (inter if slope else 0.0)
    return data, srow[::-1, 3]  # origin as (z, y, x)


def shifted_sum(volume: np.ndarray, axis: int, kernel: np.ndarray) -> np.ndarray:
    radius = len(kernel) // 2
    padded = np.pad(volume, [(radius, radius) if a == axis else (0, 0) for a in range(volume.ndim)], mode="edge")
    out = np.zeros_like(volume)
    for i, w in enumerate(kernel):
        out += w * np.take(padded, range(i, i + volume.shape[axis]), axis=axis)
    return out


def blur(volume: np.ndarray, sigma_vox: tuple[float, float, float]) -> np.ndarray:
    for axis, sigma in enumerate(sigma_vox):
        t = np.arange(-int(np.ceil(3 * sigma)), int(np.ceil(3 * sigma)) + 1)
        kernel = np.exp(-0.5 * (t / sigma) ** 2)
        volume = shifted_sum(volume, axis, kernel / kernel.sum())
    return volume


def dilate(mask: np.ndarray, steps: int) -> np.ndarray:
    for _ in range(steps):
        grown = mask.copy()
        for axis in range(3):
            grown |= np.roll(mask, 1, axis) | np.roll(mask, -1, axis)
        mask = grown
    return mask


def fill_rows(mask: np.ndarray) -> np.ndarray:
    """Fill each row between its first and last set voxel, along y and x."""
    filled = np.ones_like(mask)
    for axis in (1, 2):
        fwd = np.maximum.accumulate(mask, axis=axis)
        bwd = np.flip(np.maximum.accumulate(np.flip(mask, axis), axis=axis), axis)
        filled &= fwd & bwd
    return filled


# --- lesions ---------------------------------------------------------------

def irregular_lesion(mm: tuple[np.ndarray, ...], centre, radii, rng, lobes: float):
    """Normalised radius of a lobulated ellipsoid, and a smooth direction-dependent field."""
    z, y, x = (c - c0 for c, c0 in zip(mm, centre))
    rho = np.sqrt((x / radii[2]) ** 2 + (y / radii[1]) ** 2 + (z / radii[0]) ** 2)
    norm = np.sqrt(x ** 2 + y ** 2 + z ** 2) + 1e-6
    u = np.stack([x / norm, y / norm, z / norm])
    shape_field = np.zeros_like(rho)
    texture = np.zeros_like(rho)
    for k in range(6):
        direction = rng.normal(size=3)
        direction /= np.linalg.norm(direction)
        freq = rng.uniform(1.5, 3.0)
        proj = np.tensordot(direction, u, axes=1)
        shape_field += np.cos(freq * np.pi * proj + rng.uniform(0, 2 * np.pi)) / 6
        texture += np.cos(rng.uniform(2, 4) * np.pi * proj * np.clip(rho, 0, 1.5) + rng.uniform(0, 2 * np.pi)) / 6
    return rho / (1 + lobes * shape_field), texture / (np.abs(texture).max() + 1e-6)


# --- phantom ---------------------------------------------------------------

def build_phantom(mni_zip: Path, tbr: float, small_tbr: float, noise: float, seed: int):
    digest = hashlib.sha256(mni_zip.read_bytes()).hexdigest()
    if digest != MNI_ZIP_SHA256:
        raise SystemExit(f"{mni_zip}: sha256 {digest} does not match the MNI ICBM152 2009c release")
    with zipfile.ZipFile(mni_zip) as archive:
        gm, origin = read_nifti(archive, "gm_tal_nlin_sym_09c")
        wm, _ = read_nifti(archive, "wm_tal_nlin_sym_09c")
        csf, _ = read_nifti(archive, "csf_tal_nlin_sym_09c")
        t1, _ = read_nifti(archive, "t1_tal_nlin_sym_09c")
        brain = read_nifti(archive, "t1_tal_nlin_sym_09c_mask")[0] > 0.5

    rng = np.random.default_rng(seed)
    # MNI millimetre coordinates of every template voxel (z, y, x; RAS).
    mm = np.meshgrid(*[np.arange(n) + o for n, o in zip(gm.shape, origin)], indexing="ij", sparse=True)
    mz, my, mx = mm

    t1n = np.clip(t1 / np.percentile(t1[t1 > 0], 99), 0, 1)
    # Keep the head to a shell around the brain; the template's face region is
    # blurred by averaging.
    near_brain = blur(brain.astype(np.float32), (6, 6, 6)) > 0.03
    head = fill_rows(blur(t1n, (1, 1, 1)) > 0.12) & near_brain
    tissue = np.clip(gm + wm + csf, 0, 1)
    extra = np.where(head, 0.2 + 0.45 * np.clip((t1n - 0.15) / 0.5, 0, 1), 0.0)
    activity = gm * 1.15 + wm * 0.85 + csf * 0.3 + (1 - tissue) * extra

    # Venous sinuses: a thin shell just outside the brain along the midline
    # (superior sagittal), along the tentorium (transverse) and at the confluence.
    shell = dilate(brain, 4) & ~brain & head
    sagittal = shell & (np.abs(mx) <= 3.5) & (mz > -5)
    transverse = shell & (mz > -30) & (mz < -12) & (my < -65) & (np.abs(mx) < 60)
    confluence = (mx ** 2 + (my + 103) ** 2 + (mz + 10) ** 2) <= 7 ** 2
    sinus = (sagittal | transverse | confluence) & head
    activity[sinus] = 1.7

    # Express uptake relative to mean healthy brain so lesion values are TBRs.
    activity /= activity[(gm + wm) > 0.5].mean()

    in_brain = (gm + wm) > 0.3
    labels = np.zeros(gm.shape, dtype=np.uint8)
    labels[sinus] = 9

    # Main lesion: left temporo-parietal, lobulated, heterogeneous rim, necrotic core.
    rho, texture = irregular_lesion(mm, (12, -28, -38), (15, 17, 16), rng, lobes=0.6)
    lesion = (rho <= 1) & in_brain
    core = lesion & (rho < 0.45)
    uptake = tbr * (1 + 0.18 * texture)
    uptake = np.where(rho < 0.45, 0.8, np.where(rho < 0.6, 0.8 + (uptake - 0.8) * (rho - 0.45) / 0.15, uptake))
    activity[lesion] = uptake[lesion]
    labels[lesion & ~core] = 1
    labels[core] = 3

    # Small lesion: right frontal, near the cortex.
    rho, texture = irregular_lesion(mm, (32, 34, 28), (7, 8, 7), rng, lobes=0.2)
    small = (rho <= 1) & in_brain
    activity[small] = (small_tbr * (1 + 0.1 * texture))[small]
    labels[small] = 2

    blurred = blur(activity, (FWHM_MM / 2.355,) * 3)

    # Resample onto the PET grid: DICOM LPS -> MNI RAS flips x and y.
    axes = [(np.arange(n) - (n - 1) / 2) * s + c for n, s, c in zip(SHAPE, SPACING, CENTRE_LPS)]
    lz, ly, lx = np.meshgrid(*axes, indexing="ij")
    vox = [lz - origin[0], -ly - origin[1], -lx - origin[2]]
    image = trilinear(blurred, vox)
    truth = nearest(labels, vox)

    grain = blur(rng.standard_normal(SHAPE).astype(np.float32), (1.5 / 2.425 * 1.25, 1.5, 1.5))
    grain /= grain.std()
    image = image + noise * np.sqrt(np.clip(image, 0, None)) * grain
    return np.clip(image, 0, None) * BACKGROUND_BQML, truth, digest


def trilinear(volume: np.ndarray, vox: list[np.ndarray]) -> np.ndarray:
    lo = [np.clip(np.floor(v).astype(int), 0, n - 2) for v, n in zip(vox, volume.shape)]
    frac = [np.clip(v - l, 0, 1) for v, l in zip(vox, lo)]
    out = np.zeros(vox[0].shape, dtype=np.float64)
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                w = ((frac[0] if dz else 1 - frac[0]) * (frac[1] if dy else 1 - frac[1])
                     * (frac[2] if dx else 1 - frac[2]))
                out += w * volume[lo[0] + dz, lo[1] + dy, lo[2] + dx]
    inside = np.all([(v >= 0) & (v <= n - 1) for v, n in zip(vox, volume.shape)], axis=0)
    return np.where(inside, out, 0.0)


def nearest(volume: np.ndarray, vox: list[np.ndarray]) -> np.ndarray:
    idx = [np.clip(np.round(v).astype(int), 0, n - 1) for v, n in zip(vox, volume.shape)]
    inside = np.all([(v >= 0) & (v <= n - 1) for v, n in zip(vox, volume.shape)], axis=0)
    return np.where(inside, volume[tuple(idx)], 0).astype(np.uint8)


# --- DICOM -----------------------------------------------------------------

def uid(*parts: str) -> str:
    """Deterministic 2.25 UID derived from the phantom parameters."""
    return "2.25." + str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(["mni-fet-phantom", *parts])).int)


def write_series(image: np.ndarray, output_dir: Path, tag: str) -> Path:
    study_uid, series_uid, for_uid = uid(tag, "study"), uid(tag, "series"), uid(tag, "frame")
    series_dir = output_dir / "dataset" / "imaging_data" / PATIENT_ID / study_uid / series_uid
    series_dir.mkdir(parents=True, exist_ok=False)

    slope = float(image.max()) / 65000.0
    pixels = np.round(image / slope).astype(np.uint16)
    nz, ny, nx = SHAPE
    dz, dy, dx = SPACING
    oz, oy, ox = (c - (n - 1) / 2 * s for n, s, c in zip(SHAPE, SPACING, CENTRE_LPS))

    for k in range(nz):
        meta = FileMetaDataset()
        meta.MediaStorageSOPClassUID = PET_IMAGE_STORAGE
        meta.MediaStorageSOPInstanceUID = uid(tag, "instance", str(k))
        meta.TransferSyntaxUID = ExplicitVRLittleEndian

        ds = Dataset()
        ds.file_meta = meta
        ds.SOPClassUID = PET_IMAGE_STORAGE
        ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
        ds.SpecificCharacterSet = "ISO_IR 100"
        ds.ImageType = ["DERIVED", "PRIMARY"]
        ds.PatientName = "Synthetic^FET^Phantom"
        ds.PatientID = PATIENT_ID
        ds.PatientBirthDate = ""
        ds.PatientSex = "O"
        ds.PatientWeight = "75"
        ds.StudyInstanceUID = study_uid
        ds.SeriesInstanceUID = series_uid
        ds.FrameOfReferenceUID = for_uid
        ds.StudyID = "1"
        ds.AccessionNumber = ""
        ds.ReferringPhysicianName = ""
        ds.StudyDate = ds.SeriesDate = ds.AcquisitionDate = ds.ContentDate = "20000101"
        ds.StudyTime = ds.SeriesTime = "120000"
        ds.AcquisitionTime = ds.ContentTime = "122000"
        ds.Modality = "PT"
        ds.Manufacturer = "Synthetic"
        ds.SeriesDescription = "Synthetic static 18F-FET brain phantom (not patient data)"
        ds.StudyDescription = "Synthetic phantom"
        ds.ImageComments = ("Synthetic phantom derived from the MNI ICBM152 2009c template. "
                            "Copyright (C) 1993-2004 Louis Collins, McConnell Brain Imaging Centre, "
                            "Montreal Neurological Institute, McGill University. Not patient data.")
        ds.BodyPartExamined = "BRAIN"
        ds.SyntheticData = "YES"
        purpose = Dataset()
        purpose.CodeValue = "109100"
        purpose.CodingSchemeDesignator = "DCM"
        purpose.CodeMeaning = "Synthesizing Equipment"
        synthesizer = Dataset()
        synthesizer.Manufacturer = "Synthetic"
        synthesizer.ManufacturerModelName = "make_mni_fet_phantom.py"
        synthesizer.ContributionDescription = "Synthetic FET PET phantom from the MNI ICBM152 2009c template"
        synthesizer.PurposeOfReferenceCodeSequence = Sequence([purpose])
        ds.ContributingEquipmentSequence = Sequence([synthesizer])
        ds.SeriesNumber = 1
        ds.InstanceNumber = k + 1
        ds.ImageIndex = k + 1
        ds.NumberOfSlices = nz
        ds.SeriesType = ["STATIC", "IMAGE"]
        ds.Units = "BQML"
        ds.CountsSource = "EMISSION"
        ds.DecayCorrection = "START"
        ds.CorrectedImage = ["ATTN", "DECY", "SCAT", "RAN", "NORM"]
        ds.ActualFrameDuration = 1_200_000  # 20 min, ms
        ds.FrameReferenceTime = 0
        ds.DecayFactor = "1.0"
        ds.ImagePositionPatient = [ox, oy, oz + k * dz]
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.PatientPosition = "HFS"
        ds.SliceLocation = oz + k * dz
        ds.SliceThickness = dz
        ds.SpacingBetweenSlices = dz
        ds.PixelSpacing = [dy, dx]
        ds.Rows, ds.Columns = ny, nx
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 0
        ds.RescaleSlope = f"{slope:.6g}"
        ds.RescaleIntercept = "0"
        ds.RescaleType = "BQML"

        nuclide = Dataset()
        nuclide.CodeValue = "C-111A1"
        nuclide.CodingSchemeDesignator = "SRT"
        nuclide.CodeMeaning = "^18^Fluorine"
        tracer = Dataset()
        tracer.Radiopharmaceutical = "18F-FET (O-(2-[18F]fluoroethyl)-L-tyrosine)"
        tracer.RadiopharmaceuticalStartTime = "120000"
        tracer.RadionuclideTotalDose = "200000000"
        tracer.RadionuclideHalfLife = "6586.2"
        tracer.RadionuclidePositronFraction = "0.9673"
        tracer.RadionuclideCodeSequence = Sequence([nuclide])
        ds.RadiopharmaceuticalInformationSequence = Sequence([tracer])

        ds.PixelData = pixels[k].tobytes()
        ds.save_as(series_dir / f"{k + 1:06d}.dcm", enforce_file_format=True)
    return series_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mni-zip", type=Path, required=True, help="mni_icbm152_nlin_sym_09c_nifti.zip")
    parser.add_argument("--output-dir", type=Path, required=True, help="Input root to create (CDM/FS layout)")
    parser.add_argument("--truth", type=Path, help="Where to write the ground-truth .npz (optional)")
    parser.add_argument("--tbr", type=float, default=2.6, help="Main lesion tumour-to-background ratio")
    parser.add_argument("--small-tbr", type=float, default=2.0, help="Small lesion tumour-to-background ratio")
    parser.add_argument("--noise", type=float, default=0.07, help="Relative noise level")
    parser.add_argument("--seed", type=int, default=169)
    args = parser.parse_args()

    image, truth, _ = build_phantom(args.mni_zip, args.tbr, args.small_tbr, args.noise, args.seed)
    tag = f"tbr{args.tbr}-small{args.small_tbr}-noise{args.noise}-seed{args.seed}"
    series_dir = write_series(image, args.output_dir, tag)
    print(f"Wrote {SHAPE[0]} slices to {series_dir}")
    if args.truth:
        args.truth.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(args.truth, labels=truth, spacing=np.array(SPACING))
        print(f"Ground truth: {args.truth} (main lesion {int((truth == 1).sum())} voxels, "
              f"necrotic core {int((truth == 3).sum())}, small lesion {int((truth == 2).sum())})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

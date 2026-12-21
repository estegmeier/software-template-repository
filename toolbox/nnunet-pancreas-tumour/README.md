# nnU-Net Pancreas Tumour

This directory provides the EUCAIM packaging documentation, FEM metadata,
container provenance, and integration-test material for the nnU-Net v1 model
`Task007_Pancreas`.

The documented task segments the pancreas and pancreatic tumours in a DICOM
series and returns a DICOM SEG object.

The task is registered with the following image:

```text
harbor.eucaim.cancerimage.eu/processing-tools/nnunet-pancreas-tumour:1.1.0
```

The Dockerfile records the model-specific final image layer. It is built after
the shared `nnunet:base-1.1.0` image in the image-build pipeline; FEM uses the
final Harbor image above.

## Input and output

The input directory is given with `--input_directory`. Two layouts are
accepted, and both are supported directly:

```text
# a directory of series subdirectories
input/
├── series-1/
│   ├── image-0001.dcm
│   └── image-0002.dcm
└── series-2/
    └── image-0001.dcm

# the EUCAIM CDM/FS layout produced by the materialisor
input/
└── dataset/
    └── imaging_data/
        └── {patient_id}/
            └── {study_uid}/
                └── {series_uid}/
                    └── image-0001.dcm
```

Every directory containing `.dcm` files is processed as one series, at any
depth, so intermediate levels such as the patient and study directories need
no special handling. Non-DICOM files alongside the images, such as the CDM
clinical CSVs, are ignored. If no `.dcm` files are found the run fails with a
non-zero exit code rather than producing no output silently.

Only files with the lowercase `.dcm` extension are processed. Each series must
contain usable DICOM geometry and enough metadata to construct a DICOM SEG
object.

The task runs on one CUDA-capable GPU. It converts each series to NIfTI, runs
nnU-Net in `3d_fullres` mode, and writes one DICOM SEG file for every non-empty
prediction into a `segmentations/` subdirectory of the output directory, which
is the path the FEM task declares as its output. Output filenames use the
source `SeriesInstanceUID` when available,
or the first DICOM filename as a fallback. The result is exposed as an output
directory.

## Usage

```bash
docker run --rm --gpus all --user $(id -u):$(id -g) \
  -v "$PWD/input:/home/eucaim/nnUNet_input:ro" \
  -v "$PWD/output:/home/eucaim/nnUNet_output" \
  harbor.eucaim.cancerimage.eu/processing-tools/nnunet-pancreas-tumour:1.1.0
```

The input and output paths may also be given as arguments, which is how the
platform supplies them:

```bash
  harbor.eucaim.cancerimage.eu/processing-tools/nnunet-pancreas-tumour:1.1.0 \
  --input_directory /home/eucaim/nnUNet_input \
  --output_directory /home/eucaim/nnUNet_output
```

DICOM SEG files are written to a `segmentations/` subdirectory of the output
directory, which must be writable by the user given with `--user`.

## FEM metadata

The standalone task, bundle, and workflow are in `metadata/FEM/`. The FEM task
preserves the image command (`/bin/bash /app/start_nnunet.sh`) and sets
`nnUNet_input` and `nnUNet_output` to the input directory and FEM runtime
output directory respectively.

## Integration test

The integration test uses a fixed public input series and its corresponding
reference DICOM SEG. Input and reference output are fixtures; the runner writes
generated files only to the ignored `test/actual_output/` directory.

```bash
bash test/run_eucaim_onboarding_test.sh
```

The runner pulls the registered Harbor image and requires a GPU-capable host.
See [test/README.md](test/README.md) for the automatic setup and output
handling.

## Logging

The container writes progress to stdout and errors to stderr. The logs contain
DICOM identifiers: the SeriesInstanceUID and one SOPInstanceUID per source
instance. Their number therefore scales with the size of the input. They
contain no patient names, patient identifiers or input paths; under the
EUCAIM CDM/FS layout the input path would otherwise carry the CDM patient
identifier.

DICOM Instance UIDs are pseudonymous but linkable, so log capture should apply
the same retention and access policy as other pseudonymous study data.

## Network requirements

### Container execution

No external network access is required during nnU-Net inference.

- Incoming connections: none
- Outgoing connections: none

### Image build

Outbound HTTPS access is required during image build to download dependencies
and pretrained nnU-Net model weights.

### Test data preparation

The optional test-data downloader requires outbound HTTPS access to TCIA.

## Hardware requirements

### CPU or GPU

- One NVIDIA GPU is required for inference.
- The GPU must support CUDA 11.8 and be available through the NVIDIA Container
  Toolkit.
- Docker and Podman execution use the GPU through `--gpus all` and
  `nvidia.com/gpu=all`, respectively.
- One GPU is used per container task.
- CPU resources are required for DICOM discovery, DICOM-to-NIfTI conversion,
  preprocessing, postprocessing, and DICOM SEG creation.

### Memory

- GPU memory is used for nnU-Net `3d_fullres` inference and depends on the
  image dimensions and number of slices in the submitted series.
- System memory is used for DICOM data, converted NIfTI volumes, prediction
  arrays, and DICOM SEG generation.
- Peak memory usage depends primarily on the size of the currently processed
  series. Multiple series are processed sequentially.

Measured on the test input (181 instances) on one NVIDIA GPU with 11
GB of memory: runtime 3 minutes 45 seconds, peak GPU memory up to 8 GB.

### Storage

- Persistent storage is required for the input DICOM series and generated
  DICOM SEG files.
- Temporary writable storage is required during execution for DICOM-to-NIfTI
  conversion, nnU-Net preprocessing, prediction files, and postprocessing.
- During image build, additional storage is required for the CUDA base image,
  nnU-Net software, MITK, dependencies, and pretrained model weights.

## Container provenance

`task_containers/pancreas/dockerfile` records the model-specific image
definition. FEM pulls the registered Harbor image above.

The implementation is maintained in the
[nnUNet EUCAIM Docker repository](https://github.com/MIC-DKFZ/nnunet-eucaim-docker).
The shared base image supplies CUDA 11.8, nnU-Net v1, MITK, and the DICOM/NIfTI
conversion scripts; the task image downloads the pretrained model at build
time.

## Contact

Medical Image Computing (MIC), German Cancer Research Center (DKFZ).

## License

The container implementation is licensed under Apache-2.0; see `LICENSE`.
Use of the pretrained model weights remains subject to the license and usage
conditions of the dataset on which the model was trained.

The pretrained weights are F. Isensee, P. F. Jäger, S. A. A. Kohl, J. Petersen
and K. H. Maier-Hein, "pretrained models for 3D semantic image segmentation
with nnU-Net", Zenodo, https://doi.org/10.5281/zenodo.4003545, licensed under
CC BY-NC 4.0 (https://creativecommons.org/licenses/by-nc/4.0/). They were
trained on the Pancreas task of the Medical Segmentation Decathlon
(http://medicaldecathlon.com/).

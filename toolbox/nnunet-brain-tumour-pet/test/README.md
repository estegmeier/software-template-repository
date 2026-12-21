# EUCAIM onboarding test

`run_eucaim_onboarding_test.sh` is the reproducible smoke test for the
registered Brain PET image. It uses the committed synthetic DICOM PET series
and never changes either fixture.

No public and redistributable static 18F-FET PET brain-tumour series is
available, so the input is a phantom computed from the MNI ICBM152 brain
template (see [`example_input/README.md`](example_input/README.md)). It shows
that the container runs end to end and places a correct DICOM SEG on the
input grid; it is not a clinical validation of the model.

## Prerequisites and run

Docker or Podman with one CUDA-capable GPU and network access to the EUCAIM
Harbor registry are required. The DICOM input series is committed under
`example_input/`. From the repository root, run:

```bash
bash toolbox/nnunet-brain-tumour-pet/test/run_eucaim_onboarding_test.sh
```

The runner pulls the registered Harbor image, mounts `example_input/`
read-only, runs it as the calling user, writes to `actual_output/`, and fails
unless the container creates at least one output file. `actual_output/` is
ignored by Git; `example_output/` remains the committed reference.

`INPUT_DIR` must contain at least one directory holding DICOM files. Both a
directory of series subdirectories and the EUCAIM CDM/FS layout are accepted.

## Regenerating the input

`make_mni_fet_phantom.py` needs Python 3 with `numpy` and `pydicom`, and the
MNI ICBM152 2009c template archive (55 MB). The script checks the archive's
SHA-256 and reads it without unpacking. With its default parameters it
reproduces the committed series byte for byte:

```bash
curl -fLO https://www.bic.mni.mcgill.ca/~vfonov/icbm/2009/mni_icbm152_nlin_sym_09c_nifti.zip
python3 toolbox/nnunet-brain-tumour-pet/test/make_mni_fet_phantom.py \
  --mni-zip mni_icbm152_nlin_sym_09c_nifti.zip --output-dir /tmp/phantom
```

`--truth truth.npz` also writes the phantom's lesion and sinus labels, for
scoring a segmentation against the known geometry. The template is not
redistributed in this repository; its licence and the requested citations are
in [`example_input/DATA_LICENSE.md`](example_input/DATA_LICENSE.md).

## Optional paths

Supported variables are `CONTAINER_RUNTIME=docker|podman`, `INPUT_DIR`, and
`OUTPUT_DIR`. Syntax can be checked with:

```bash
bash -n toolbox/nnunet-brain-tumour-pet/test/run_eucaim_onboarding_test.sh
```

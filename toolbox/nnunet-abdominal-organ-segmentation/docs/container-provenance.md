# Container provenance

The production image is:

```text
harbor.eucaim.cancerimage.eu/processing-tools/nnunet-abdominal-organ-segmentation:1.1.0
```

The task definition in `task_containers/abdominal/dockerfile` is built from
the shared `nnunet:base-1.1.0` image. That base provides CUDA, nnU-Net v1,
MITK, and the DICOM conversion scripts; the task image adds the
`Task017_AbdominalOrganSegmentation` pretrained model at build time.

The final image command is `/bin/bash /app/start_nnunet.sh`. It converts input
DICOM series to NIfTI, executes `nnUNet_predict` in `3d_fullres` mode, and
converts predictions to DICOM SEG.

`nnunet:base-1.1.0` is a build-only dependency, not an EUCAIM tool or FEM
runtime dependency. It is built from the
[nnunet-eucaim-docker repository](https://github.com/MIC-DKFZ/nnunet-eucaim-docker)
at commit `0bb3da7d880c44b555d1439833de94b50db294a8`. The base build context
includes `nnunet-base/Dockerfile`, `nnunet-base/start_nnunet.sh`,
`nnunet-base/scripts/`, and `nnunet-base/nnunetv1.patch`. The container
sources are Apache-2.0 licensed.

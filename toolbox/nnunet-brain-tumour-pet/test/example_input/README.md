# Test input

This directory holds a committed synthetic DICOM PET series for the Brain PET
onboarding test. It is a computed phantom, not a patient scan: no public and
redistributable static 18F-FET PET brain-tumour series is available.

The phantom imitates a static 18F-FET acquisition on the model's training
grid (1.25 mm in-plane, 2.425 mm slices, 192 x 192 x 63 voxels). Its anatomy
comes from the MNI ICBM152 2009c brain template. Uptake is set relative to
mean healthy brain:

- grey matter 1.15, white matter 0.85, CSF 0.3, skull and scalp 0.2 to 0.65;
- venous sinuses at blood-pool level 1.7, a known FET false-positive site;
- a lobulated left temporo-parietal lesion with heterogeneous rim uptake
  (tumour-to-background ratio 2.6) and a cold necrotic core;
- a small right frontal lesion (ratio 2.0);
- 5 mm FWHM blurring and correlated noise.

The series was produced by [`../make_mni_fet_phantom.py`](../make_mni_fet_phantom.py)
with its default parameters; see [`../README.md`](../README.md) for how to
regenerate it. The script is deterministic and reproduces these files byte
for byte.

Its identifiers are recorded in [`../test_dataset.yaml`](../test_dataset.yaml);
provenance, licence and citation in [`DATA_LICENSE.md`](DATA_LICENSE.md).

The data is laid out in the EUCAIM CDM/FS structure, matching what the
materialisor delivers on the platform:

```text
example_input/
└── dataset/
    └── imaging_data/
        └── {patient_id}/
            └── {study_uid}/
                └── {series_uid}/
                    └── *.dcm
```

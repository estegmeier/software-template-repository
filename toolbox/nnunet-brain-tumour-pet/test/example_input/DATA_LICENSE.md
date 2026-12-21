# Data provenance and licence

`SYNTH-FET-002` is a synthetic DICOM PET series computed by
[`../make_mni_fet_phantom.py`](../make_mni_fet_phantom.py). It contains no
patient data and was not derived from any patient image.

## Source

The anatomy is taken from the ICBM 2009c Nonlinear Symmetric template
(MNI152NLin2009cSym, RRID:SCR_008796): its grey matter, white matter and CSF
probability maps, brain mask and T1-weighted image. The template is a
population average of 152 adult MRI scans and does not represent any
individual.

- Download: https://www.bic.mni.mcgill.ca/~vfonov/icbm/2009/mni_icbm152_nlin_sym_09c_nifti.zip
- SHA-256: `ed981b4611ddd797a22f539035979723ecb1badebd06dcd85df149b5ef00890d`
- The template files are not redistributed here; the generator reads them
  from the downloaded archive.

## Modifications

The generator assigns static 18F-FET uptake values to the tissue classes,
adds venous sinuses and two synthetic lesions, applies 5 mm FWHM blurring,
resamples to a 192 x 192 x 63 grid (1.25 x 1.25 x 2.425 mm) and adds
correlated noise. It then writes DICOM PET instances whose patient, date and
device fields hold fixed placeholder values. Every instance sets Synthetic
Data (0008,001C) to `YES`, names the generator as Synthesizing Equipment in
Contributing Equipment Sequence (0018,A001), and carries the copyright notice
below in `ImageComments`.

## Licence

The DICOM files in this directory and the reference segmentation in
[`../example_output/`](../example_output/), which the tool computed from them,
are distributed under `Apache-2.0 AND LicenseRef-HPND-MNI`: the modifications
listed above under the Apache License 2.0 of this package (see
[`../../LICENSE`](../../LICENSE)), and the template-derived anatomy under the
template's licence (`LicenseRef-HPND-MNI`, as TemplateFlow labels it), whose
notice must be kept in all copies:

```text
Copyright (C) 1993-2004 Louis Collins, McConnell Brain
Imaging Centre, Montreal Neurological Institute, McGill University.
Permission to use, copy, modify, and distribute this software and
its documentation for any purpose and without fee is hereby granted,
provided that the above copyright notice appear in all copies.  The
authors and McGill University make no representations about the
suitability of this software for any purpose.  It is provided "as
is" without express or implied warranty.  The authors are not
responsible for any data loss, equipment damage, property loss, or
injury to subjects or patients resulting from the use or misuse of
this software package.
```

The generator script itself contains no template data and is distributed
under the Apache License 2.0 alone.

## Citation

The template authors ask that these publications be cited when the atlas is
used:

- V. S. Fonov, A. C. Evans, K. Botteron, C. R. Almli, R. C. McKinstry,
  D. L. Collins and BDCG. Unbiased average age-appropriate atlases for
  pediatric studies. NeuroImage 54(1), 2011.
  https://doi.org/10.1016/j.neuroimage.2010.07.033
- V. S. Fonov, A. C. Evans, R. C. McKinstry, C. R. Almli and D. L. Collins.
  Unbiased nonlinear average age-appropriate brain templates from birth to
  adulthood. NeuroImage 47(Suppl. 1), S102, 2009.
  https://doi.org/10.1016/S1053-8119(09)70884-5

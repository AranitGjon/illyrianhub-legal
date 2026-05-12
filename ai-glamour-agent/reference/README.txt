Put the master face reference image for the active persona here.

For Alessia Vale, the filename must be:
    alessia_vale_master_face.png

This image is used by:
- IP-Adapter / Reference-only ControlNet at generation time
- The face-distance check in scripts/compliance_checker.py

Guidelines for the master face:
- Generate once at high resolution (>= 1024x1024)
- Front-facing, neutral expression, even lighting
- Same makeup style and hair color as defined in personas/alessia_vale.json
- Confirm she clearly reads as 25+ before using as the locked identity
- Do not use a real person's photo, a celebrity, or a stolen influencer image

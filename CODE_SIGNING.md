# Code signing

The Windows installer and app of Wukong Save Editor are **not code-signed yet**. Windows SmartScreen may warn the first
time you run the installer ("Windows protected your PC": click **More info**, then **Run anyway**).

Every release is built from this repository's source by GitHub Actions
([.github/workflows/windows-release.yml](.github/workflows/windows-release.yml)), and the release lists the SHA-256 of
each file in `SHA256SUMS.txt`. To check a download in PowerShell:

```
Get-FileHash .\WukongSaveEditor-1.0.0-windows-x64-setup.exe
```

and compare the hash with the one in `SHA256SUMS.txt`.

This app never uses Save Garage's signing setup or keys, and its builds are not official Save Garage releases.

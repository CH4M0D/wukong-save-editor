# Security

## Reporting a problem

Please don't open a public issue for a security problem. Report it privately with GitHub's
[private vulnerability reporting](https://github.com/CH4M0D/wukong-save-editor/security/advisories/new) on this
repository.

Say what you found, which version, and how to reproduce it. Don't include your own saves, PSN name, account ID or IP
addresses.

This is a modified, unofficial version of Save Garage. Please don't report problems in this app to the Save Garage
team. A problem that is in Save Garage's own code goes to them too: see
[their security policy](https://github.com/NotHGM/save-garage/blob/main/SECURITY.md).

## What counts

Wukong Save Editor runs on your own computer, and the PS5 talks to it over your home network. A security problem is,
for example:

- a way for another device on the network to reach the app's pages, its files or the saves it holds;
- the app sending a save, an account ID or a sign-in anywhere it shouldn't (its only online service is GarlicSaves);
- a crafted save or zip that makes the app write outside its own folders.

## Versions

Only the latest release gets fixes.

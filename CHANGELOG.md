# Changelog

## [0.8.0](https://github.com/nandomoreirame/mm-guard/compare/v0.7.0...v0.8.0) (2027-01-01)


### Features

* **service:** add tokens= and rank= for the Griffa tokens and the Legend rank ([511b763](https://github.com/nandomoreirame/mm-guard/commit/511b76326869007aae61c4af0adf0b4bac73b296))
* **service:** add tokens=settle to clear the balance left on the Griffa trade screen ([78c2ca1](https://github.com/nandomoreirame/mm-guard/commit/78c2ca1f17bd7308c2917a5898dd38f9732bf16a))


### Bug Fixes

* **service:** fill health to the biggest bar seen, not a fixed 1000 ([0d4e6e7](https://github.com/nandomoreirame/mm-guard/commit/0d4e6e73f009d98c9d67c818e819949db7fb8482))
* **service:** learn the health max from the game clamp instead of a sticky peak ([1db2dfe](https://github.com/nandomoreirame/mm-guard/commit/1db2dfe4ace9dc6c339e5b59a5c02ad1d4b45608))

## [0.7.0](https://github.com/nandomoreirame/mm-guard/compare/v0.6.0...v0.7.0) (2026-12-31)


### Features

* **web:** add the phone panel page source ([f11814f](https://github.com/nandomoreirame/mm-guard/commit/f11814fb5ea8cf957b04616a26cdd6962533c5fc))
* **web:** add the phone panel server as the mm_web package ([0330304](https://github.com/nandomoreirame/mm-guard/commit/0330304b91a0db5ccbde65921ea9eac2805e31eb))
* **window:** add the phone panel controller and its QR code ([1c02ffb](https://github.com/nandomoreirame/mm-guard/commit/1c02ffb136d5984c7c9f1427e5abd04e2d6f6510))
* **window:** turn the phone panel on from the Service tab with a QR code ([6f6cdb9](https://github.com/nandomoreirame/mm-guard/commit/6f6cdb9501602ebd8bacd0e682d05232c648c440))


### Bug Fixes

* **service:** scale health and automatic heal to the biggest health seen ([7d84c2b](https://github.com/nandomoreirame/mm-guard/commit/7d84c2bf80bfe1cd46247aa67a470b2e0e7a74a6))

## [0.6.0](https://github.com/nandomoreirame/mm-guard/compare/v0.5.1...v0.6.0) (2026-12-31)


### Features

* **window:** show the author and the source code link on the About page ([fc3326f](https://github.com/nandomoreirame/mm-guard/commit/fc3326f2bc80462b2bf9f516dca1257506e69c6f))


### Bug Fixes

* **service:** learn the boost capacity only from the player's own object ([a2360ab](https://github.com/nandomoreirame/mm-guard/commit/a2360abf2dc73917452d733671ce605b5e5298b7))

## [0.5.1](https://github.com/nandomoreirame/mm-guard/compare/v0.5.0...v0.5.1) (2026-12-31)


### Bug Fixes

* **service:** find the fuel record after the game changes its id ([5ce075e](https://github.com/nandomoreirame/mm-guard/commit/5ce075e4225736d0e11a51031237d0208a9109ca))

## [0.5.0](https://github.com/nandomoreirame/mm-guard/compare/v0.4.0...v0.5.0) (2026-12-30)


### Features

* **service:** keep the boost always full and refill it at once ([0cad8c2](https://github.com/nandomoreirame/mm-guard/commit/0cad8c2bc2a75c6c018a8b8ad4841c08b5d8fb51))

## [0.4.0](https://github.com/nandomoreirame/mm-guard/compare/v0.3.0...v0.4.0) (2026-12-30)


### Features

* **service:** add a mode that removes the harpoon reload wait ([3d9b53f](https://github.com/nandomoreirame/mm-guard/commit/3d9b53fc87412bcc8f0ebc3ffa97785388b3b3b8))
* **service:** add an automatic health mode ([b420002](https://github.com/nandomoreirame/mm-guard/commit/b4200021a72a4d47b77908c562094648ec5d4724))
* **service:** make god mode keep the car at 100 and fill nothing ([8d1c7ec](https://github.com/nandomoreirame/mm-guard/commit/8d1c7ec3a82019a7d5ae9dbcb75a97716c6d1304))
* **service:** refill every weapon to 99 ammo instead of the belt top ([acdcd9f](https://github.com/nandomoreirame/mm-guard/commit/acdcd9f1999c0c66f330bd3300fba882c5a734ce))
* **service:** refill the boost only when no whole charge is left ([9715c68](https://github.com/nandomoreirame/mm-guard/commit/9715c6830ef53101969ca9117abeb75c04f191d7))
* **service:** repair the car slowly instead of jumping to 90% ([a4e12e1](https://github.com/nandomoreirame/mm-guard/commit/a4e12e13fc623d78a8896f95fe2c718c9ef2d8bd))
* **window:** drop the lookout posts from the map tab ([cab3f7b](https://github.com/nandomoreirame/mm-guard/commit/cab3f7b195087565fcc885c755dc300c7e6ee8a2))
* **window:** rename the harpoon switch to fast harpoon reload ([1b95c96](https://github.com/nandomoreirame/mm-guard/commit/1b95c9650e035350df63ec813afb80cff4491303))
* **window:** show only the ammo count on the card ([7a60775](https://github.com/nandomoreirame/mm-guard/commit/7a60775f62f5307f5bab2ccce939e1eb8bc72ca7))


### Bug Fixes

* **service:** count the magazine in the 99 ammo target ([b1cf976](https://github.com/nandomoreirame/mm-guard/commit/b1cf9769d1db0fe56d6c5c0a147ba11a8238b5c8))
* **service:** make the ammo total 99 whatever is loaded ([f3a9813](https://github.com/nandomoreirame/mm-guard/commit/f3a9813e267d56c048d2463d8dcdc41d963be237))
* **service:** search the harpoon object in small steps ([cb8d49d](https://github.com/nandomoreirame/mm-guard/commit/cb8d49d54e813e2deaac320c303a4bd992e15179))

## [0.3.0](https://github.com/nandomoreirame/mm-guard/compare/v0.2.0...v0.3.0) (2026-12-30)


### Features

* **window:** lock the car, fuel and boost cards until the player has a vehicle ([584184a](https://github.com/nandomoreirame/mm-guard/commit/584184ae94bd9b0ff7b638c6b75f329a2b518f02))
* **window:** show the slot and save time of the running save at the top ([90b8346](https://github.com/nandomoreirame/mm-guard/commit/90b83464386362d9185bc2ef99c378c7807f38a5))


### Bug Fixes

* **service:** do not show or fill a weapon the player does not own ([ae1addc](https://github.com/nandomoreirame/mm-guard/commit/ae1addc831ecbceeac661eb0ad8b9c15c011029d))
* **service:** skip a weapon the player does not own without a message in a combined fill ([781f2c4](https://github.com/nandomoreirame/mm-guard/commit/781f2c442bab4549240ec81e1b2d1fa69d0ab65c))
* **window:** fill only the weapons the ammo card lists ([9e645d2](https://github.com/nandomoreirame/mm-guard/commit/9e645d2cd5aeda9b5474563ce7908051f5f009bd))
* **window:** keep the boost card locked while there is no car, even when it reads 0 ([e10cb35](https://github.com/nandomoreirame/mm-guard/commit/e10cb358567af3f69e1b83adf2bc3ef33ea6e28f))
* **window:** list only the weapons the service reports in the ammo card ([ef8dfb8](https://github.com/nandomoreirame/mm-guard/commit/ef8dfb8c83860be879dc42fc171ff8596e8e050a))

## [0.2.0](https://github.com/nandomoreirame/mm-guard/compare/v0.1.1...v0.2.0) (2026-12-30)


### Features

* **service:** hide map markers by type ([a6d201b](https://github.com/nandomoreirame/mm-guard/commit/a6d201b73b89df4f861088846629d5955dc9ce70))
* **window:** add a Map tab to hide markers on the game map ([fac8a6f](https://github.com/nandomoreirame/mm-guard/commit/fac8a6fa55bd5dc02c307eb4c2e258c800474d01))
* **window:** choose the window language in the About page ([3545383](https://github.com/nandomoreirame/mm-guard/commit/3545383b6e5dfb47a5112d0f7179bb0f4c7dc4fb))
* **window:** describe every mode, reorder the Modes tab and rename nitro to boost ([08f5843](https://github.com/nandomoreirame/mm-guard/commit/08f5843626f059386edca7839bb077cd61a7be50))

## [0.1.1](https://github.com/nandomoreirame/mm-guard/compare/v0.1.0...v0.1.1) (2026-12-30)


### Bug Fixes

* **service:** count the shells in the weapon, not only the bag ([e9e9eed](https://github.com/nandomoreirame/mm-guard/commit/e9e9eed72fa852e24a6968460637c199418dc8f0))
* **window:** show the shells in the weapon plus the bag in the ammo card ([50ed249](https://github.com/nandomoreirame/mm-guard/commit/50ed249b854082e4ee872128b3012ef3a5cc3283))

## 0.1.0 (2026-12-30)


### Features

* **assets:** add the symbolic icons and the app icon ([e02480d](https://github.com/nandomoreirame/mm-guard/commit/e02480d83385969f5fe104bc795527ed307539b4))
* **assets:** bundle the Oswald, Barlow Condensed and JetBrains Mono fonts ([47dcc42](https://github.com/nandomoreirame/mm-guard/commit/47dcc42e4f6edbd92c1127bbcf8a88158e72e5cb))
* **service:** add the mm-guard service, the memory backend and the mm-fill client ([d8b6218](https://github.com/nandomoreirame/mm-guard/commit/d8b6218ed3fd3f307a66b94b6fa5a3a164da8e6e))
* **window:** add the GTK4 shell, service client, theme and translations ([2a60efa](https://github.com/nandomoreirame/mm-guard/commit/2a60efae2f58d81dc76228f1113603ad482b09e2))
* **window:** add the resources, modes, service, logs and about pages ([daa511e](https://github.com/nandomoreirame/mm-guard/commit/daa511ea3d07b3cde964b477cabe62000ff10b58))

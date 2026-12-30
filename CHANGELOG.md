# Changelog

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

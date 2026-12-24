# R0.9.3 source overlays

The Android and iOS touch patches use the verified R0.9.3 update and shadow candidates as their preimages. The source manifest records hashes for the available preimages and release postimages. The Android patch applies to the Java staging directory and packaged settings. The iOS patch applies to the UIKit app staging root and includes the formal launcher title as well as the preset.

The launcher update implementations are in the Android controls and iOS GitHub source directories. The iOS launcher's viewDidAppear calls DS2AutoCheckGitHubUpdate when the launcher is visible and no game is running. The shadow patches use each renderer's own baseline. Android uses four explicit taps and iOS clamps the sample to one atlas texel.

The offline fixture builders exercise the production touch sources with stand-in input state. The physical devices and raw media are covered separately in the owner's local evidence. The packaging tool takes previously verified binaries from the local build workspace.

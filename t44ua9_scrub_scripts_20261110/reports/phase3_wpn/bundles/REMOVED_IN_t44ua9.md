# Removed artifacts (t44ua9)

The following tracked compressed artifacts were removed from branch sprint/t44ua9-scrub-scripts-20261110 because a deep scan
(tar members / git objects carried by the bundle) found the removed real-holdings constant or real-holdings snapshot inside them.
They cannot be scrubbed in place without rebuilding them (which would no longer be the original evidence), and no fake
replacement is allowed. The original files remain in the local formal repository and in earlier branches (not modified).
The SHA256SUMS / manifest files in this directory are kept unchanged as the historical record of those artifacts.

| file | original sha256 |
|---|---|
| quant-desk_sprint_wpm_wpn_20261106.git.bundle | 1ddcf7bb8acb12ef979418c3b961c7f89e404843885f3681f7676b6eb82d0cbd |

# Removed artifacts (t44ua9)

The following tracked compressed artifacts were removed from branch sprint/t44ua9-scrub-scripts-20261110 because a deep scan
(tar members / git objects carried by the bundle) found the removed real-holdings constant or real-holdings snapshot inside them.
They cannot be scrubbed in place without rebuilding them (which would no longer be the original evidence), and no fake
replacement is allowed. The original files remain in the local formal repository and in earlier branches (not modified).
The SHA256SUMS / manifest files in this directory are kept unchanged as the historical record of those artifacts.

| file | original sha256 |
|---|---|
| handoff_docs_20261106T010305.tar.gz | 9170640ab0bfd180522f6977bcd73e200d74f66c73799fd04b6629f5f7a118ab |
| quant-desk_final_20261106T010305.git.bundle | 5ec4fa6e9b5e0e794076b91b61e7f58009077393a7a76927468ab7cfa17827e7 |
| quant-desk_final_20261106T010305.tar.gz | be1305e0a2c1d5476b709a31b44f2fafe1e1ea89afb4b10194e941b8eb031b6d |
| quant-desk_wpA_20261105T165242.git.bundle | ff1ca6e915c2d4daf91cb73518c7d3716c44affab7d93996b01ddc2047e6fc5c |
| quant-desk_wpA_20261105T165242.tar.gz | b617cbf16a25b312cff45de941d02300208622b207577e320c992768ffcd0b55 |

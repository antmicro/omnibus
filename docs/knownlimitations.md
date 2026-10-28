# Known Limitations

## Different sources in address maps
The syntax allows specification of address maps that are different for each source, due to how crossbar generation script works this is not yet supported.

## No errors on INCR accesses crossing 
Underlying components decode only on initial address, if an access escapes this range then it is still guided to the same destination.


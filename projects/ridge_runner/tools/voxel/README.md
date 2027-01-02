The voxel ground prototype: never called by the game (the polygon ground of src/view.c is what it draws), and its
16K height map is what took the program past 0xFFFF. Kept here, out of the build (RETROKIT-36).
vox_host.c draws it on the host from ground.c's maps with the SDK's voxel.c.

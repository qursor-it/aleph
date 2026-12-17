1. Take the two command-line arguments as SOURCE and TARGET, compared as byte strings.
2. If SOURCE equals TARGET, print the line "0" and then the line SOURCE, both ending with LF, and stop.
3. Keep a map from place name to a map from neighbour name to the smallest known road length.
4. Read roads.txt line by line. Split each line on whitespace and ignore lines with no fields. Take fields A, B and W (W parsed as an integer). If A equals B ignore the road. Otherwise record a two-way road between A and B, keeping only the minimum length when the same pair appears again.
5. Compute shortest distances to TARGET with Dijkstra on the undirected road map: set the distance of TARGET to 0 and put the pair (0, TARGET) in a min-priority queue keyed by distance.
6. Repeatedly pop the smallest element from the priority queue. Skip it when its distance is not the current stored distance of that place. Otherwise, for every neighbour of the place with road length w, if distance of the place plus w is smaller than the neighbour's stored distance (or the neighbour has none), store the new distance and push (new distance, neighbour).
7. If SOURCE has no stored distance, print the single line "unreachable" with LF and stop.
8. Build the route list starting with SOURCE and set current to SOURCE. While current is not TARGET: examine current's neighbours; keep those whose road length plus the neighbour's distance equals the current place's distance. If none exists, print "unreachable" with LF and stop. Otherwise pick the candidate whose name is smallest in ASCII byte order, append it to the route and make it the new current place.
9. Print the stored distance of SOURCE in decimal on the first line and the route names joined by " -> " on the second line, each ending with LF.

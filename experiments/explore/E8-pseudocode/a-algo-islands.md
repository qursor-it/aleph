1. Read map.txt as a whole string. If it is empty there are no rows. Otherwise remove one trailing LF if present and split the rest into rows on LF.
2. Let height be the number of rows and width be the length of the longest row (zero when there are no rows). Pad every row on the right with water characters so every row has width characters. Treat the padded grid as the grid everywhere below.
3. Keep a visited grid for land cells, initially false everywhere, and an empty list of island records. Each record holds anchor row, anchor column, size and perimeter.
4. Scan the grid cells in reading order, row by row from the top and column by column from the left.
5. When the scanned cell is land and has not been visited, start a breadth-first flood fill for a new island. Its anchor is this cell (row and column, both counted from 1). Mark the cell visited, set size and perimeter to 0, and put the cell in a queue.
6. While the island queue is not empty, take the cell from the front and add 1 to size. Look at its four side neighbours, up, down, left and right. For each neighbour, if it lies outside the grid or is water, add 1 to perimeter. Otherwise it is land. If it has not been visited yet, mark it visited and put it at the back of the queue.
7. When the queue empties, append the island record with the anchor, size and perimeter.
8. Sort the island records by size descending, then anchor row ascending, then anchor column ascending.
9. Count lakes with a second visited grid for water cells, initially false. Scan the grid in reading order again. When the scanned cell is water and not visited, start a breadth-first flood fill with this cell, a queue and a flag that says whether any cell of the component touches the border.
10. While the lake queue is not empty, take the cell from the front. If it is in the first or last row or in the first or last column of the padded grid, set the border flag. For each of its four side neighbours inside the grid that is water and not visited, mark it visited and push it.
11. When the queue empties, if the border flag is still false, add 1 to the lake count.
12. Build the output lines: first "islands N" with the number of islands; then for each sorted island record one line with anchor row, anchor column, size and perimeter separated by single spaces; then "lakes K" with the lake count. Print every line followed by LF.

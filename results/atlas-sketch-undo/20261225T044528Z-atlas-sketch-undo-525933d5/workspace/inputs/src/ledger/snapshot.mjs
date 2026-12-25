export function restore(path, pairs) {
  for (let i=0;i<pairs.length;i++) {
    const pt=path.points[i]
    pt.x=pairs[i][0]
    pt.y=pairs[i][1]
  }
}

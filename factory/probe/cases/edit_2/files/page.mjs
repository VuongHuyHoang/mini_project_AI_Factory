// Trả về các phần tử của một trang. Trang đầu tiên là trang 1.
export function getPage(items, page, size) {
  const start = (page - 1) * size;
  return items.slice(start, start + size - 1);
}

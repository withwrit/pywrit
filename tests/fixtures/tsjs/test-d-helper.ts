// Fixture negative: the `test-d-helper.ts` filename contains `test-d`
// but does not end in `.test-d.ts`, so the suffix match must not fire
// and this write stays reported.
export function updateRow(connection: any, id: string) {
  connection.update(id); // expect: db-write
}

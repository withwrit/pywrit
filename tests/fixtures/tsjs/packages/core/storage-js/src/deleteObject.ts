// Fixture: a monorepo layout (packages/<workspace-module>/src/) with a
// real write call. The reported verb domain must be the module
// (storage_js), not the workspace container (packages).
export async function removeObject(path: string) {
  return fetch(`/object/${path}`, { method: "DELETE" }); // expect: fetch-write
}

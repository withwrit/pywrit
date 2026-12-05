// Fixture: in-memory Map/Set mutations are not database writes.
// Lines tagged `expect:` must be flagged with that rule; untagged
// Map/Set mutations must stay silent.
interface FileStore {
  remove(rel: string): void;
}

interface AttachedStore {
  files: FileStore;
  baseline: Map<string, string>;
  pendingDeletes: Map<string, number>;
  sentShas: Map<string, string>;
}

const store: AttachedStore = {
  files: new FileStore(),
  baseline: new Map(),
  pendingDeletes: new Map(),
  sentShas: new Map(),
};

const local = new Set<string>();
const cache = new Map<string, string>();

export async function syncStore(db: any, k: string, rel: string) {
  store.baseline.delete(k);
  store.pendingDeletes.delete(k);
  store.sentShas = new Map();
  store.sentShas.delete(k);
  local.delete(k);
  cache.delete(k);
  store.baseline.set(k, "sha");
  await store.files.remove(rel); // expect: db-write
  await db.users.delete(k); // expect: db-write
}

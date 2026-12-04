// Fixture: JS private methods and class constructors as verb sources
// (anthropic-sdk-typescript shape). A `#`-private method name keeps its
// marker in the tree-sitter name, and a write inside a `constructor` has
// no real method name at all; neither may leak into the inferred verb.
// The `#` is stripped (`#syncPath` -> sync, `#removeLocal` -> delete via
// the remove synonym, `#corroboratedDelete` -> corroborated) and a
// constructor site falls back to the kind action (exec -> run). A
// `#`-private read stays silent.
import * as cp from 'node:child_process';

export class MemorySync {
  store: any;
  #proc: any;

  constructor(dir: string) {
    this.#proc = cp.spawn('/bin/bash', ['--noprofile', '--norc'], { cwd: dir }); // expect: child-process
  }

  async #syncPath(rel: string): Promise<void> {
    this.store.pendingDeletes.delete(rel); // expect: db-write
  }

  async #removeLocal(rel: string): Promise<void> {
    this.store.pendingDeletes.delete(rel); // expect: db-write
  }

  async #corroboratedDelete(rel: string): Promise<void> {
    this.store.pendingDeletes.delete(rel); // expect: db-write
  }

  #readLocal(rel: string): unknown {
    // Read on the same store: silent.
    return this.store.baseline.get(rel);
  }
}

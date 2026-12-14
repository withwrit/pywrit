// Fixture: product-named injected client field writes (resend-node
// shape). Resource classes store the HTTP client as a field named after
// the product and dispatch every call through it: the raw callee chain
// is exactly [this, <prop>, <verb>] with a write verb, the first
// argument is a string or template literal holding a path (contains
// `/`), and a handler second argument means route registration instead.
// Type arguments are part of the shape but never required. Reads, route
// receivers, path-less strings, variable urls, longer chains, and bare
// product receivers stay silent. Lines tagged `expect:` must be flagged
// with that rule.
declare const app: any;
declare const resend: any;
const base = '/api-keys';

class ApiKeys {
  constructor(private readonly resend: any) {}

  async create(payload: unknown, requestOptions = {}) {
    const data = await this.resend.post<unknown>( // expect: this-client-write
      '/api-keys',
      payload,
      requestOptions,
    );
    return data;
  }

  async update(id: string, payload: unknown) {
    return this.resend.patch<unknown>(`/api-keys/${id}`, payload); // expect: this-client-write
  }

  async remove(id: string) {
    return this.resend.delete<unknown>(`${base}/${id}`); // expect: this-client-write
  }

  async replace(id: string, payload: unknown) {
    return this.resend.put<unknown>(`/api-keys/${id}`, payload); // expect: this-client-write
  }

  async purge(id: string) {
    return this.resend.del<unknown>(`/api-keys/${id}`); // expect: this-client-write
  }

  async createLegacy(payload: unknown) {
    // JS form of the same convention: no type argument, still fires.
    return this.resend.post('/api-keys/legacy', payload); // expect: this-client-write
  }

  async list() {
    // Read verb on the same injected field: silent.
    return this.resend.get<unknown>('/api-keys');
  }
}

class RouterShell {
  constructor(private readonly router: any, private readonly sdk: any) {}

  mount(appInstance: any, payload: unknown) {
    // Bare route receiver: no leading `this`, route registration.
    app.post('/users', (req: unknown, res: unknown) => res);
    // Route-registration prop: this.router is Express-style mounting.
    this.router.post('/users', (req: unknown, res: unknown) => res);
    this.app.post('/users', (req: unknown, res: unknown) => res);
    // Handler second argument means route registration even on a
    // non-route prop: silent, arrow or function expression alike.
    this.sdk.post('/users', (req: unknown) => req);
    this.sdk.post('/users', function (req: unknown) { return req; });
    // A call segment is not a client field: silent.
    this.build().post('/users', payload);
  }

  build(): any {
    return this.sdk;
  }
}

class Sessions {
  constructor(private readonly cache: any) {}

  async evict() {
    // No path slash in the first argument: a cache eviction, silent.
    return this.cache.delete('session-key');
  }
}

class Emails {
  constructor(private readonly resend: any) {}

  async forward(url: string, payload: unknown) {
    // Variable first argument: no path literal, silent in this slice.
    return this.resend.post(url, payload);
  }

  async send(payload: unknown) {
    // Chain longer than three segments: out of family, silent.
    return this.resend.emails.send(payload);
  }
}

// No leading `this`: a bare product receiver is not this family.
function sendDirect(payload: unknown) {
  return resend.post('/emails', payload);
}

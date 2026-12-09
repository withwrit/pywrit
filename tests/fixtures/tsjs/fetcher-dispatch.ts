// Fixture: Fern fetcher dispatch writes (plaid-node / square-node
// shape). A fetcher call whose first argument resolves to a request
// object with a literal write method is a write site; GET, method-less,
// variable-method, and unbound arguments stay silent. Lines tagged
// `expect:` must be flagged with that rule.
declare const core: any;
declare const fetcher: any;

export async function createAccount(body: unknown) {
  return core.fetcher({ method: "POST", url: "accounts/create", body }); // expect: request-object-write
}

export async function updateAccount(body: unknown) {
  return fetcher({ method: "PUT", url: "accounts/update", body }); // expect: request-object-write
}

export class DomainsClient {
  private _options: any;
  async registerDomain(body: unknown) {
    return (this._options.fetcher ?? core.fetcher)({ method: "DELETE", url: "v2/apple-pay/domains", body }); // expect: request-object-write
  }
}

export async function boundRequest(body: unknown) {
  const request = { method: "PATCH", url: "accounts/patch", body };
  return core.fetcher(request); // expect: request-object-write
}

// Negatives: reads and plumbing never fire.

export async function getAccount() {
  return core.fetcher({ method: "GET", url: "accounts/get" });
}

export class ReadClient {
  private _options: any;
  async listDomains() {
    return (this._options.fetcher ?? core.fetcher)({ method: "GET", url: "v2/apple-pay/domains" });
  }
}

export async function noMethod(body: unknown) {
  return core.fetcher({ url: "accounts/create", body });
}

export async function passthrough(args: any) {
  return core.fetcher({ method: args.method, url: args.url });
}

export async function unbound(options: unknown) {
  return core.fetcher(options);
}

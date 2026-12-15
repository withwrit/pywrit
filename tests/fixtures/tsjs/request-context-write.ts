// Fixture: OpenAPI Generator request-context writes
// (hubspot-api-nodejs shape). Every operation builds a request context
// carrying the HTTP method as an enum argument
// (makeRequestContext(path, HttpMethod.POST)) and dispatches it through
// middleware, so the method literal lives only in the HttpMethod.<VERB>
// member expression. The callee chain tail is exactly
// `makerequestcontext` with any receiver, and any argument that is the
// enum member with a write verb (POST / PUT / PATCH / DELETE) fires.
// GET reads, variable and string methods, wrong callee tails, wrong
// enum objects, and strings or comments mentioning the shape stay
// silent. Lines tagged `expect:` must be flagged with that rule.
declare const server: any;
declare const _config: any;
declare function makeRequestContext(path: string, method: any): any;

enum HttpMethod {
  GET = 'GET',
  POST = 'POST',
  PUT = 'PUT',
  PATCH = 'PATCH',
  DELETE = 'DELETE',
}

enum OtherMethod {
  POST = 'POST',
}

class BasicApiRequestFactory {
  // Bare callee: in codegen/apis/ the generator emits a helper named
  // makeRequestContext as well, so the receiver varies by file.
  public async create(input: unknown): Promise<any> {
    const path = '/crm/v3/objects/{objectType}';
    const requestContext = makeRequestContext(path, HttpMethod.POST); // expect: request-context-write
    return requestContext;
  }

  public async update(objectType: string, objectId: string): Promise<any> {
    const path = `/crm/v3/objects/${objectType}/${objectId}`;
    return _config.baseServer.makeRequestContext(path, HttpMethod.PATCH); // expect: request-context-write
  }

  public async replace(objectType: string, objectId: string): Promise<any> {
    const path = `/crm/v3/objects/${objectType}/${objectId}`;
    return server.makeRequestContext(path, HttpMethod.PUT); // expect: request-context-write
  }

  public async archive(objectType: string, objectId: string): Promise<any> {
    const path = `/crm/v3/objects/${objectType}/${objectId}`;
    return this.configuration.baseServer.makeRequestContext(path, HttpMethod.DELETE); // expect: request-context-write
  }

  public async upsert(objectType: string, input: unknown): Promise<any> {
    const path = `/crm/v3/objects/${objectType}`;
    // The enum argument may ride anywhere in the argument list.
    return _config.baseServer.makeRequestContext(path, HttpMethod.PUT, input); // expect: request-context-write
  }

  public async getPage(objectType: string): Promise<any> {
    const path = `/crm/v3/objects/${objectType}`;
    // Read: GET never fires.
    return _config.baseServer.makeRequestContext(path, HttpMethod.GET);
  }

  public async gateway(endpoint: string, httpMethod: any): Promise<any> {
    // servers.ts definition plumbing: a variable method is no signal.
    return server.makeRequestContext(endpoint, httpMethod);
  }

  public async legacy(endpoint: string): Promise<any> {
    // A string method is not the enum member: silent in this slice.
    return server.makeRequestContext(endpoint, 'POST');
  }

  public async build(path: string): Promise<any> {
    // Wrong callee tail and wrong enum object: silent.
    const other = otherContext(path, HttpMethod.POST);
    return server.makeRequestContext(path, OtherMethod.POST) || other;
  }
}

// A string mentioning `makeRequestContext(path, HttpMethod.POST)` is
// documentation, not a node: never a site.
const SHAPE_NOTE = 'makeRequestContext(path, HttpMethod.POST)';

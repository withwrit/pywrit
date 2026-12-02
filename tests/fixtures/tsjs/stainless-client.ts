// Fixture: Stainless generated-SDK resource classes (openai-node shape).
// Every generated resource stores the core client as this._client and
// routes each call through it, so the write surface is wrapped-client
// calls, not calls on a bare client binding. Write verbs on the wrapped
// client are http-client-write even inside a write-named resource method
// (that rule keeps its first-match classification); .get reads and
// paginated helpers stay silent.
type RequestOptions = { headers?: Record<string, string> };

class APIResource {
  _client: any;
}

export class Videos extends APIResource {
  create(body: unknown, options?: RequestOptions): Promise<unknown> {
    return this._client.post('/videos', { body, ...options }); // expect: http-client-write
  }

  retrieve(videoID: string, options?: RequestOptions): Promise<unknown> {
    // Read verb on the wrapped client: silent.
    return this._client.get(`/videos/${videoID}`, options);
  }

  remix(videoID: string, body: unknown): Promise<unknown> {
    return this._client.post(`/videos/${videoID}/remix`, { body }); // expect: http-client-write
  }

  delete(videoID: string, options?: RequestOptions): Promise<unknown> {
    return this._client.delete(`/videos/${videoID}`, { ...options }); // expect: http-client-write
  }

  list(query?: unknown, options?: RequestOptions): unknown {
    // Paginated read helper: silent.
    return this._client.getAPIList('/videos', { query, ...options });
  }
}

export class Embeddings {
  client: any;

  create(body: unknown): Promise<unknown> {
    // Bare client binding already fired before this slice (http.ts shape);
    // pinned here next to the wrapped-client cases.
    return this.client.post('/embeddings', { body }); // expect: http-client-write
  }
}

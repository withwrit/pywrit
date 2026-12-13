// Fixture: endpoint-definition objects (notion-sdk-js shape). A variable
// declarator whose value is an object literal with a literal write
// method, a path pair, and at least two params pairs is a write site at
// the definition line; reads, variable methods, request objects without
// params keys, inline dispatch arguments, nested pair values, and
// one-params-pair objects stay silent. Lines tagged `expect:` must be
// flagged with that rule.
export const createPage = { // expect: endpoint-definition-write
  method: "post",
  pathParams: [],
  queryParams: ["filter_properties"],
  bodyParams: ["parent", "properties"],
  path: (): string => `pages`,
} as const;

export const updatePage = { // expect: endpoint-definition-write
  method: "patch",
  pathParams: ["page_id"],
  queryParams: [],
  bodyParams: ["properties"],
  path: (args: { page_id: string }): string => `pages/${args.page_id}`,
};

export const deleteBlock = { // expect: endpoint-definition-write
  method: "delete",
  pathParams: ["block_id"],
  queryParams: [],
  bodyParams: [],
  path: (args: { block_id: string }): string => `blocks/${args.block_id}`,
} satisfies Record<string, unknown>;

// Negatives: none of these may be flagged.

export const getPage = {
  method: "get",
  pathParams: ["page_id"],
  queryParams: [],
  bodyParams: [],
  path: (args: { page_id: string }): string => `pages/${args.page_id}`,
} as const;

export const dispatchDefinition = {
  method: definition.method,
  pathParams: [],
  queryParams: [],
  bodyParams: ["parent"],
  path: (): string => `pages`,
};

export const request = { method: "POST", url: "/v3/mail/send" };

export function register(client) {
  return client.register({
    method: "post",
    path: "pages",
    pathParams: [],
    bodyParams: ["parent"],
  });
}

export const holder = {
  nested: {
    method: "post",
    path: "pages",
    pathParams: [],
    bodyParams: ["parent"],
  },
};

export const archivePage = {
  method: "patch",
  path: "pages",
  bodyParams: ["archived"],
};

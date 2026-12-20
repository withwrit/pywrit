// Fixture: endpoint tuples (chargebee-node shape). An array literal
// of at least five elements with an identifier action literal, an
// uppercase POST/PUT/PATCH/DELETE method literal, a slash-leading
// url prefix, a null or slash-leading url suffix, and a boolean
// hasPathParameters flag is a write site at the array start line;
// GET tuples, lowercase methods, short arrays, and wrong shapes stay
// silent. Lines tagged `expect:` must be flagged with that rule.
type Method = 'GET' | 'POST' | 'PUT' | 'DELETE';
type EndpointTuple = [
  action: string,
  method: Method,
  urlPrefix: string,
  urlSuffix: string | null,
  hasPathParameters: boolean,
  options?: object,
];

export const Endpoints = {
  subscription: [
    [ // expect: endpoint-tuple-write
      'create',
      'POST',
      '/subscriptions',
      null,
      false,
      { isIdempotent: true },
    ],
    [ // expect: endpoint-tuple-write
      'updateForCustomer',
      'PUT',
      '/customers',
      '/subscriptions',
      true,
    ],
    [ // expect: endpoint-tuple-write
      'updateBillingInfo',
      'PATCH',
      '/billing_info',
      null,
      true,
      { isIdempotent: false },
    ],
    ['delete', 'DELETE', '/subscriptions', '/cancel', false], // expect: endpoint-tuple-write

    // Negatives: none of these may be flagged.
    ['list', 'GET', '/subscriptions', null, false],
    ['create', 'post', '/subscriptions', null, false],
    ['create', 'POST', '/subscriptions'],
    [`retrieve`, 'POST', '/subscriptions', null, false],
    ['retrieve', METHOD, '/subscriptions', null, false],
    ['schedule', 'HEAD', '/subscriptions', null, false],
    ['create thing', 'POST', '/subscriptions', null, false],
    ['/create', 'POST', '/subscriptions', null, false],
    [ACTION, 'POST', '/subscriptions', null, false],
    ['create', 'POST', 'subscriptions', null, false],
    ['create', 'POST', PATH, null, false],
    ['create', 'POST', Endpoints.prefix, null, false],
    ['create', 'POST', '/subscriptions', 'subscriptions', false],
    ['create', 'POST', '/subscriptions', 3, false],
    ['create', 'POST', '/subscriptions', SUFFIX, false],
    ['create', 'POST', '/subscriptions', null, 'false'],
    ['create', 'POST', '/subscriptions', null, 1],
    ['create', 'POST', '/subscriptions', null, HAS_PATHS],
    ['create', 'POST', '/subscriptions', null, { enabled: true }],
  ],
};

// A string or comment mentioning the shape never fires: node-based.
const MENTION = "['create', 'POST', '/subscriptions', null, false]";

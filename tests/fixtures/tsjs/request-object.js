// Fixture: request-object dispatch writes (sendgrid-nodejs shape). A call
// whose callee tail is request or api is a write site when its first
// argument resolves to a request object with a literal write method;
// GET and method-less objects, the builders, and non-object arguments
// stay silent. Lines tagged `expect:` must be flagged with that rule.
function send(mail) {
  const request = {
    method: 'POST',
    url: '/v3/mail/send',
    body: mail,
  };
  return this.client.request(request, cb); // expect: request-object-write
}

function batch(context, data) {
  const request = {
    method: 'POST',
    uri: '/v3/contactdb/recipients',
    body: data,
  };
  return context.sg.request(request); // expect: request-object-write
}

function confirm(sg, body) {
  var request = sg.emptyRequest({
    method: 'POST',
    path: '/v3/mail/send',
    body,
  });
  sg.API(request, function(error, response) { // expect: request-object-write
    return response;
  });
}

function inline(client) {
  return client.request({method: 'DELETE', url: '/v3/templates/t1'}); // expect: request-object-write
}

function requestByAssign(req) {
  requestByAssign.last = {method: 'PUT', url: '/v3/asm/groups'};
  return this.client.request(req); // not collected: req is never bound
}

// Negatives: reads and non-request arguments never fire.

function getTemplates(sg) {
  var request = sg.emptyRequest({method: 'GET', path: '/v3/templates'});
  sg.API(request, function(error, response) {
    return response;
  });
}

function getBatch(client) {
  const request = {method: 'GET', url: '/v3/mail/batch'};
  return client.request(request);
}

function noMethod(client) {
  const request = {url: '/v3/suppression/bounces'};
  return client.request(request);
}

function passthrough(client, options) {
  return client.request(options);
}

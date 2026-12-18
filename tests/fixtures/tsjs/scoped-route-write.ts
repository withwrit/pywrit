// Fixture: scoped-route dispatch writes (the dropbox-sdk-js shape).
// The SDK write surface is generated routes dispatching positionally
// through this.request(route, arg, auth, host, style, scope, options),
// so the callee carries no write verb and no method literal; every
// style is a POST underneath and the style and scope literals are the
// only write signal. A site is a member call whose tail lowercased is
// exactly `request` (a bare request(...) has no receiver and never
// fires), with at least six arguments, a string or template literal
// route path containing a `/` first, a string literal `rpc` or
// `upload` style at argument 4, and a string literal scope at
// argument 5 whose final dot segment is write, modify, delete, or
// permanent_delete (an upload fires whatever the scope says). Read,
// list, member, and openid scope suffixes, a download style even with
// a write scope, a null scope with rpc style, fewer than six
// arguments, a slash-less, variable, or member route argument, a
// variable or unknown style, a variable scope, a wrong tail, and
// strings mentioning the shape stay silent. Lines tagged `expect:`
// must be flagged with that rule.
declare const arg: any;
declare const options: any;
declare const routePath: string;
declare const style: string;
declare const scope: string;
declare const routes: any;
declare function request(...args: any[]): any;

routes.filesDeleteV2 = function (arg: any, options: any): any {
  return this.request('files/delete_v2', arg, 'user', 'api', 'rpc', 'files.content.write', options); // expect: scoped-route-write
};

routes.createFolder = function (arg: any, options: any): any {
  const client: any = this;
  return client.request(`files/create_folder_v2`, arg, 'user', 'api', 'rpc', 'files.content.write', options); // expect: scoped-route-write
};

routes.uploadFile = function (arg: any, options: any): any {
  return this.request('files/upload', arg, 'user', 'content', 'upload', 'files.content.write', options); // expect: scoped-route-write
};

routes.uploadAvatar = function (arg: any, options: any): any {
  // An upload is a write whatever the scope says.
  return this.request('account/set_profile_photo', arg, 'user', 'content', 'upload', 'account_info.read', options); // expect: scoped-route-write
};

routes.updateMember = function (arg: any, options: any): any {
  const dropbox: any = this;
  return dropbox.request('team/members/set_profile', arg, 'team', 'api', 'rpc', 'team.member.modify', options); // expect: scoped-route-write
};

routes.deleteMember = function (arg: any, options: any): any {
  return this.client.request('team/members/remove', arg, 'team', 'api', 'rpc', 'team.member.delete', options); // expect: scoped-route-write
};

routes.purgeFile = function (arg: any, options: any): any {
  return this.request('files/permanently_delete', arg, 'user', 'api', 'rpc', 'files.permanent_delete', options); // expect: scoped-route-write
};

routes.getMetadata = function (arg: any, options: any): any {
  // Read scope: silent.
  return this.request('files/get_metadata', arg, 'user', 'api', 'rpc', 'files.metadata.read', options);
};

routes.listFolder = function (arg: any, options: any): any {
  // List scope: silent.
  return this.request('files/list_folder', arg, 'user', 'api', 'rpc', 'files.metadata.list', options);
};

routes.getMember = function (arg: any, options: any): any {
  // Member scope suffix: silent.
  return this.request('team/members/get_info', arg, 'team', 'api', 'rpc', 'team.member', options);
};

routes.getAccount = function (arg: any, options: any): any {
  // Openid scope suffix: silent.
  return this.request('account/get_current_account', arg, 'user', 'api', 'rpc', 'openid', options);
};

routes.downloadFile = function (arg: any, options: any): any {
  // Download style never fires, even with a write scope.
  return this.request('files/download', arg, 'user', 'content', 'download', 'files.content.write', options);
};

routes.revokeToken = function (arg: any, options: any): any {
  // Null scope with rpc style: a real write the signal cannot prove,
  // out of this family.
  return this.request('auth/token/revoke', arg, 'user', 'api', 'rpc', null, options);
};

routes.shortDispatch = function (arg: any, options: any): any {
  // Fewer than six arguments: silent.
  return this.request('files/delete_v2', arg, 'user', 'api', 'rpc');
};

routes.slashlessRoute = function (arg: any, options: any): any {
  // Argument 0 without a slash: silent.
  return this.request('delete', arg, 'user', 'api', 'rpc', 'files.content.write', options);
};

routes.variableRoute = function (arg: any, options: any): any {
  // Variable argument 0: silent.
  return this.request(routePath, arg, 'user', 'api', 'rpc', 'files.content.write', options);
};

routes.memberRoute = function (arg: any, options: any): any {
  // Member argument 0: silent.
  return this.request(routes.deletePath, arg, 'user', 'api', 'rpc', 'files.content.write', options);
};

routes.variableStyle = function (arg: any, options: any): any {
  // Variable argument 4: silent.
  return this.request('files/delete_v2', arg, 'user', 'api', style, 'files.content.write', options);
};

routes.unknownStyle = function (arg: any, options: any): any {
  // Unknown style literal: silent.
  return this.request('files/delete_v2', arg, 'user', 'api', 'stream', 'files.content.write', options);
};

routes.variableScope = function (arg: any, options: any): any {
  // Variable argument 5 with rpc style: silent.
  return this.request('files/delete_v2', arg, 'user', 'api', 'rpc', scope, options);
};

routes.bareDispatch = function (arg: any, options: any): any {
  // Bare callee, no receiver: never a site in this family.
  return request('files/delete_v2', arg, 'user', 'api', 'rpc', 'files.content.write', options);
};

routes.wrongTail = function (arg: any, options: any): any {
  // Wrong tail: silent.
  return this.dispatch('files/delete_v2', arg, 'user', 'api', 'rpc', 'files.content.write', options);
};

// A string mentioning the shape is documentation, not a node: never a
// site.
const SHAPE_NOTE = "this.request('files/delete_v2', arg, 'user', 'api', 'rpc', 'files.content.write', options)";

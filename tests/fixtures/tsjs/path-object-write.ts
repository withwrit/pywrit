// Fixture: path-object write verbs (the pusher-http-node shape). The
// SDK write surface is a write-verb call on a receiver that is not
// http-hinted, carrying the request as an options object whose `path`
// property holds the URL (pusher.post({ path: "/events", body })), so
// no hint leads the verb and no rule reads the path object. The callee
// must be a member call whose lowercased tail is post / put / patch /
// delete (a bare post(...) has no receiver and never fires); the first
// argument must be an object literal carrying a `path` pair whose
// value is a string or template literal containing a `/`. Reads (get
// with the same object), a path-less object, a slash-less path value,
// a string or variable first argument, a send tail, and strings
// mentioning the shape stay silent. The definition plumbing
// (Pusher.prototype.post dispatching a variable options object through
// requests.send) never fires either. Lines tagged `expect:` must be
// flagged with that rule.
declare const requests: any;

class Pusher {
  private config: any;

  post(options: any): any {
    // Plumbing: a variable options object is no path literal, and the
    // send tail is no write verb. Never a site.
    return requests.send(
      this.config,
      Object.assign({}, options, { method: "POST" })
    );
  }

  get(options: any): any {
    return requests.send(
      this.config,
      Object.assign({}, options, { method: "GET" })
    );
  }

  send(options: any): any {
    return requests.send(this.config, options);
  }

  trigger(channel: string, eventName: string, data: any): any {
    const event = { name: eventName, data: data };
    return this.post({ path: "/events", body: event }); // expect: path-object-write
  }

  updateChannel(channelId: string, fields: any): any {
    return this.put({ path: `/channels/${channelId}`, body: fields }); // expect: path-object-write
  }

  patchChannel(channelId: string, fields: any): any {
    return this.patch({ path: `/channels/${channelId}`, body: fields }); // expect: path-object-write
  }

  deleteChannel(channelId: string): any {
    return this.delete({ path: `/channels/${channelId}` }); // expect: path-object-write
  }

  terminateUserConnections(userId: string): any {
    // Template-literal path value.
    return this.post({ path: `/users/${userId}/terminate_connections`, body: {} }); // expect: path-object-write
  }

  createEvent(body: any): any {
    // A non-this, non-hint receiver fires too.
    const pusher: any = this;
    return pusher.post({ path: "/events", body: body }); // expect: path-object-write
  }

  replaceEvent(body: any): any {
    const eventsApi: any = this;
    return eventsApi.put({ path: "/events", body: body }); // expect: path-object-write
  }

  archiveEvent(eventId: string): any {
    const events: any = this;
    return events.delete({ path: `/events/${eventId}` }); // expect: path-object-write
  }

  readChannels(): any {
    // Read verb with the same object shape: silent.
    return this.get({ path: "/channels" });
  }

  sendRaw(options: any): any {
    // The tail is no write verb: silent.
    return this.send({ path: "/events" });
  }

  triggerNoPath(body: any): any {
    // No path property: silent.
    return this.post({ body: body });
  }

  triggerRelative(body: any): any {
    // A slash-less path value is no URL: silent.
    return this.post({ path: "events", body: body });
  }

  triggerStringPath(body: any): any {
    // String first argument: a different shape, not this family.
    return this.post("/events", body);
  }

  triggerVariable(options: any): any {
    // Variable first argument: not an object literal, silent.
    return this.post(options);
  }
}

// Bare callee, no receiver: never a site in this family.
declare function post(options: any): any;
function bareCall(body: any): any {
  return post({ path: "/events", body: body });
}

// A string mentioning the shape is documentation, not a node: never a
// site.
const SHAPE_NOTE = 'pusher.post({ path: "/events", body: event })';

// A hint receiver is claimed by the table rule first: one site,
// http-client-write, never a second path-object-write.
function createViaClient(body: any): any {
  const client: any = null;
  return client.post({ path: "/events", body: body }); // expect: http-client-write
}

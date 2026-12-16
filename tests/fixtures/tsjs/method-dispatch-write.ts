// Fixture: positional method dispatch writes (airtable.js shape). The
// SDK write surface dispatches positionally through `runAction` with
// the HTTP method as the first argument
// (this._base.runAction('post', `/${name}/`, {}, body, callback)), so
// no call verb and no config object ever fires. The callee chain tail
// (lowercased, as at the call site) is one of runaction / makerequest /
// sendrequest / apirequest / dispatchrequest with any receiver (bare
// included); the first argument is a write-method string literal (any
// case) or a same-function name whose latest assignment before the
// dispatch is a write literal or a ternary whose both arms are write
// literals; the second argument is a string or template literal with a
// slash. `get` literals, mixed get/post variables, unassigned
// variables, wrong callee tails, variable second arguments, and
// slash-less paths stay silent, as do comments and strings mentioning
// the shape. Lines tagged `expect:` must be flagged with that rule.
declare function runAction(method: string, path: string, query: any, body: any, done: any): void;
declare function otherDispatch(method: string, path: string): void;

type Callback = (err: any, results?: any) => void;

class Table {
  private _base: any;
  private _table: any;

  _urlEncodedNameOrId(): string {
    return 'tbl';
  }

  createRecords(recordsData: any, done: Callback): void {
    this._base.runAction( // expect: method-dispatch-write
      'post',
      `/${this._urlEncodedNameOrId()}/`,
      {},
      {records: recordsData},
      done
    );
  }

  replaceRecord(recordId: string, cellValuesByName: any, done: Callback): void {
    // Literal dispatches on the other tails and a deeper receiver.
    this._table._base.makeRequest( // expect: method-dispatch-write
      'PATCH',
      `/${this._urlEncodedNameOrId()}/${recordId}`,
      {},
      {fields: cellValuesByName},
      done
    );
  }

  updateRecords(isDestructiveUpdate: boolean, recordsData: any, done: Callback): void {
    // Both ternary arms are write literals: the name stays live.
    const method = isDestructiveUpdate ? 'put' : 'patch';
    this._base.runAction(method, // expect: method-dispatch-write
      `/${this._urlEncodedNameOrId()}/`, {}, {records: recordsData}, done);
  }

  destroyRecords(recordIds: string[], done: Callback): void {
    this._base.sendRequest( // expect: method-dispatch-write
      'delete',
      `/${this._urlEncodedNameOrId()}`,
      {records: recordIds},
      null,
      done
    );
  }

  upsertRecords(recordsData: any, done: Callback): void {
    // Bare dispatch callee, no receiver.
    runAction( // expect: method-dispatch-write
      'put',
      `/${this._urlEncodedNameOrId()}/`,
      {},
      {records: recordsData},
      done
    );
  }

  archiveRecord(recordId: string, done: Callback): void {
    // Method case varies; an apiRequest tail fires too.
    this._base.apiRequest( // expect: method-dispatch-write
      'Delete',
      `/${this._urlEncodedNameOrId()}/${recordId}`,
      {},
      null,
      done
    );
  }

  importRecords(recordsData: any, done: Callback): void {
    // A plain reassignment to a write literal keeps the name live.
    let method: string = 'get';
    method = 'delete';
    this._base.dispatchRequest(method, // expect: method-dispatch-write
      `/${this._urlEncodedNameOrId()}/import`, {}, {records: recordsData}, done);
  }

  fetchRecord(recordId: string, done: Callback): void {
    // Read: a 'get' literal never fires.
    this._table._base.runAction(
      'get',
      `/${this._urlEncodedNameOrId()}/${recordId}`,
      {},
      null,
      done
    );
  }

  listRecords(pageSize: number, offset: string | null, done: Callback): void {
    // Mixed shape: the latest binding before the dispatch is the 'get'
    // assignment, so the variable method is a read here.
    let method: string;
    let path: string;
    let listRecordsData: any = null;
    if (pageSize > 100 || offset) {
      listRecordsData = {pageSize};
      method = 'post';
    } else {
      method = 'get';
      path = `/${this._urlEncodedNameOrId()}/`;
    }
    this._base.runAction(method, path!, {}, listRecordsData, done);
  }

  searchRecords(field: string, done: Callback): void {
    // A mixed get/post ternary kills the name: silent.
    const method = field ? 'post' : 'get';
    this._base.runAction(method, `/${this._urlEncodedNameOrId()}/search`, {}, null, done);
  }

  gateway(method: string, path: string, done: Callback): void {
    // Plumbing: a variable method with no qualifying assignment.
    this._base.runAction(method, path, {}, null, done);
  }

  migrate(recordId: string, done: Callback): void {
    // Wrong callee tail: never a site in this family.
    otherDispatch('post', `/${this._urlEncodedNameOrId()}/${recordId}`);
  }

  touchRecord(recordId: string, done: Callback): void {
    // The second argument is a variable, not a path literal: silent.
    const recordPath = `/${this._urlEncodedNameOrId()}/${recordId}`;
    this._base.runAction('post', recordPath, {}, null, done);
  }

  bulkTouch(recordsData: any, done: Callback): void {
    // A slash-less second argument is no path shape: silent.
    this._base.runAction('post', 'records', {}, {records: recordsData}, done);
  }
}

// A string mentioning the shape is documentation, not a node: never a
// site.
const SHAPE_NOTE = "this._base.runAction('post', `/${name}/`, {}, body, done)";

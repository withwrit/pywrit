// Fixture: path-first callApi dispatch writes (the node-asana shape).
// The SDK write surface is generated Api classes dispatching path-first
// through the shared client (`this.apiClient.callApi('/tasks', 'POST',
// ...)`), the swagger-codegen / OpenAPI Generator javascript shape:
// callApi(path, httpMethod, ...), path first, method second. A site is
// a member call whose raw chain keeps at least two segments (a bare
// callApi(...) has no receiver and never fires) and whose tail
// lowercased is exactly `callapi`, with at least two arguments,
// argument 0 a string or template literal containing a `/`, and
// argument 1 a string or template literal whose lowercased value is
// one of post / put / patch / delete (any case). GET reads, a bare
// callApi callee, a wrong tail, a slash-less, variable, or member
// argument 0, a variable, member, or unknown literal argument 1, fewer
// than two arguments, a reversed order, the plumbing definition and
// its internal bare superagent call, and strings or comments
// mentioning the shape stay silent. Lines tagged `expect:` must be
// flagged with that rule, on the line the tagged comment ends (the
// closing `);` of a wrapped call), so wrap only the trailing
// arguments and keep the path and method literals on the call line.
declare const pathParams: any;
declare const queryParams: any;
declare const headerParams: any;
declare const formParams: any;
declare const postBody: any;
declare const authNames: any;
declare const contentTypes: any;
declare const accepts: any;
declare const returnType: any;
declare const routePath: string;
declare const writePath: string;
declare const httpMethod: string;
declare const http: any;
declare function callApi(...args: any[]): any;
declare function superagent(method: any, url: any): any;

export class TasksApi {
    private apiClient: any;

    addDependenciesForTaskWithHttpInfo(body: any, task_gid: any): any {
        return this.apiClient.callApi('/tasks/{task_gid}/addDependencies', 'POST', pathParams, queryParams, headerParams, formParams, postBody, // expect: call-api-write
            authNames, contentTypes, accepts, returnType);
    }

    createTaskWithHttpInfo(body: any): any {
        return this.apiClient.callApi('/tasks', 'POST', pathParams, queryParams, headerParams, formParams, postBody); // expect: call-api-write
    }

    deleteTaskWithHttpInfo(task_gid: any): any {
        return this.apiClient.callApi(`/tasks/${task_gid}`, 'DELETE', pathParams, queryParams); // expect: call-api-write
    }

    patchTaskWithHttpInfo(body: any, task_gid: any): any {
        return this.apiClient.callApi('/tasks/{task_gid}', 'PATCH', pathParams, queryParams); // expect: call-api-write
    }

    updateTaskWithHttpInfo(body: any, task_gid: any): any {
        return this.apiClient.callApi('/tasks/{task_gid}', 'PUT', pathParams, queryParams); // expect: call-api-write
    }

    addTagToTaskWithHttpInfo(body: any, task_gid: any): any {
        // Lowercase method literal: fires on any receiver spelling.
        const client: any = this;
        return client.apiClient.callApi('/tasks/{task_gid}/addTag', 'post', pathParams, queryParams); // expect: call-api-write
    }

    replaceWorkspaceForTaskWithHttpInfo(body: any, task_gid: any): any {
        return this.apiClient.callApi(`/tasks/${task_gid}/replaceWorkspace`, 'put', pathParams, queryParams); // expect: call-api-write
    }

    getTaskWithHttpInfo(task_gid: any): any {
        // A GET read: silent.
        return this.apiClient.callApi('/tasks/{task_gid}', 'GET',
            pathParams, queryParams, headerParams, formParams, postBody);
    }

    bareCallApi(body: any): any {
        // Bare callee, no receiver: never a site in this family.
        return callApi('/tasks', 'POST', pathParams, queryParams);
    }

    wrongTailCall(body: any): any {
        // Wrong tail: silent.
        return this.apiClient.call('/tasks', 'POST', pathParams, queryParams);
    }

    wrongTailMakeRequest(body: any): any {
        // Path-first makeRequest is not this family, and the
        // method-dispatch family needs the method first: silent.
        return this.apiClient.makeRequest('/tasks', 'POST', pathParams, queryParams);
    }

    slashlessPath(body: any): any {
        // Argument 0 without a slash: silent.
        return this.apiClient.callApi('delete', 'POST', pathParams, queryParams);
    }

    variablePath(body: any): any {
        // Variable argument 0: silent.
        return this.apiClient.callApi(routePath, 'POST', pathParams, queryParams);
    }

    memberPath(body: any): any {
        // Member argument 0: silent.
        return this.apiClient.callApi(http.writePath, 'POST', pathParams, queryParams);
    }

    variableMethod(body: any): any {
        // Variable argument 1: silent.
        return this.apiClient.callApi('/tasks', httpMethod, pathParams, queryParams);
    }

    memberMethod(body: any): any {
        // Member argument 1: silent.
        return this.apiClient.callApi('/tasks', http.method, pathParams, queryParams);
    }

    unknownMethod(body: any): any {
        // Unknown method literal: silent.
        return this.apiClient.callApi('/tasks', 'HEAD', pathParams, queryParams);
    }

    oneArgument(body: any): any {
        // Fewer than two arguments: silent.
        return this.apiClient.callApi('/tasks');
    }

    reversedOrder(body: any): any {
        // Method first, path second on callApi: argument 0 has no
        // slash, argument 1 is no method, so both tests fail: silent.
        return this.apiClient.callApi('POST', '/tasks', pathParams, queryParams);
    }
}

export class ApiClient {
    callApi(path: any, httpMethod: any, ...rest: any[]): any {
        // The plumbing definition: a method definition, not a call,
        // and the internal superagent call is bare with a variable
        // method, so both stay silent.
        const url: any = {};
        return superagent(httpMethod, url);
    }
}

// A string mentioning the shape is documentation, not a node: never a
// site.
const SHAPE_NOTE = "this.apiClient.callApi('/tasks/{task_gid}', 'POST', pathParams, queryParams)";
// this.apiClient.callApi('/tasks', 'POST', pathParams, queryParams) in
// a comment is not a node either.

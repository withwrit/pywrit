// Fixture: tsd type assertions modeled on slackapi/node-slack-sdk
// packages/web-api/test/types/methods/apps.test-d.ts. A .test-d.ts file
// holds no runtime code and expectError(...) never executes, so the
// db-write-shaped calls below are suppressed as test-infra (never an
// `expect:` finding). The scan output tests pin the suppression counts,
// so lines carry no `expect:` tags.
import { expectAssignable, expectError } from 'tsd';
import { WebClient } from '../../../src/WebClient';

const web = new WebClient('TOKEN');

// apps.user.connection.update
// -- sad path
expectError(web.apps.user.connection.update()); // lacking argument
expectError(web.apps.user.connection.update({})); // empty argument
expectError(
  web.apps.user.connection.update({
    user_id: 'U1234', // missing status
  }),
);
expectError(
  web.apps.user.connection.update({
    status: 'connected', // missing user_id
  }),
);
// -- happy path
expectAssignable<Parameters<typeof web.apps.user.connection.update>>([
  {
    user_id: 'U1234',
    status: 'connected',
  },
]);

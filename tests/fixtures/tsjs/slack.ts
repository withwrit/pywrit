// Fixture: Slack WebClient bindApiCall method definitions. Lines tagged
// `expect:` must be flagged with that rule.
export abstract class Methods {
  public readonly chat = {
    postMessage: bindApiCall<ChatPostMessageArguments, ChatPostMessageResponse>( // expect: slack-bindapicall
      this,
      'chat.postMessage',
    ),
    postEphemeral: bindApiCallWithOptionalArgument(this, 'chat.postEphemeral'), // expect: slack-bindapicall
    deleteScheduledMessage: bindApiCall(this, 'chat.deleteScheduledMessage'), // expect: slack-bindapicall
    // Reads stay silent: a list tail, an info tail.
    list: bindApiCallWithOptionalArgument(this, 'conversations.list'),
    info: bindApiCall(this, 'users.info'),
  };
  public readonly conversations = {
    create: bindApiCall(this, 'conversations.create'), // expect: slack-bindapicall
  };
  public readonly admin = {
    analytics: {
      // A get* compound tail is a read, so it stays silent.
      getFile: bindApiCall(this, 'admin.analytics.getFile'),
    },
  };
  // A bindApiCall call with a variable method name is not a signal.
  public dynamic(methodName: string) {
    return bindApiCall(this, methodName);
  }
  // A bindApiCall mention inside a comment never fires:
  // postMessage: bindApiCall(this, 'chat.postMessage')
}

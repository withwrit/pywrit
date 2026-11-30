// Fixture: query-builder write methods (postgrest-js shape). Lines tagged
// `expect:` must be flagged with that rule.
export class PostgrestQueryBuilder {
  /**
   * Insert rows. Example:
   *   await client.from('todos').insert({ task: 'buy milk' })
   */
  select(columns = '*', head = false) {
    const method = head ? 'HEAD' : 'GET'
    return new PostgrestFilterBuilder({ method })
  }
  eq(column, value) {
    return this
  }
  order(column) {
    return this
  }
  insert(values) { // expect: builder-write
    const method = 'POST'
    return new PostgrestFilterBuilder({ method, body: values })
  }
  upsert(values) { // expect: builder-write
    const method = 'POST'
    return new PostgrestFilterBuilder({ method })
  }
  update(values) { // expect: builder-write
    const method = 'PATCH'
    return new PostgrestFilterBuilder({ method })
  }
  delete() { // expect: builder-write
    const method = 'DELETE'
    return new PostgrestFilterBuilder({ method })
  }
}

// Same-named methods with no write-method assignment are not builders.
class LocalStore {
  insert(item) {
    this.items.push(item)
  }
  update(item) {
    this.items.set(item.id, item)
  }
}

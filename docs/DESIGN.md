# Review and delivery design

A dictionary is sealed after registration, with locally meaningful leaf codes and explicit family codes. A review board independently freezes a clip inventory, its target dictionary and two contributing roles. Review forms refer to reusable dictionaries and to a clip from the board. Forms have independent revision sequences by clip and role. Repeating a receipt can recover the existing value. Reusing that revision with changed content fails transactionally.

The report reads the latest eligible forms against the board inventory. It records missing roles and repeated reviewers and computes agreement on the remaining pairs. Reports can be explored by locale, label transitions and dictionary version. Summary and export operate from the same view within an operation. A prepared artifact keeps a content digest and can be retrieved or previewed independently of later submissions.

The training desk records live client profiles, and issues durable pickup tickets per request. A profile update and an export are separate actions with separate lifecycles. A pickup retains the issued profile version and the artifact digest. Download checks the existing ticket's revocation flag and pinned bytes. The CLI and HTTP gateway use the same command registry and database transactions.

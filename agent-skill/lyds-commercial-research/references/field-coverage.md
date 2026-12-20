# Coverage contract

| Area | Required evidence | If absent |
|---|---|---|
| Organization identity | Stable ID or explicit human review; source URL and scope | Do not merge on name alone |
| Segment and geography | Public source that supports the stated company or unit | Review |
| Decision-maker | Name, current role, relationship scope and source | `not_researched` or `not_found` with search scope |
| Profile and contact | Direct public professional URL or business-published channel | Preserve separate status per field |
| Digital/technology diagnosis | Observable pages, forms, tools or platform with URL/date | No inference about effectiveness or pain |
| Qualification | Owner-defined offer, ICP, rules and evidence | Review; never infer intent |
| Opportunity and approach | Publicly supported context and a question, not a claim of need | Leave as a hypothesis for human review |
| Provenance | URL, access date, source type, claim and relationship scope | Do not mark the field confirmed |

The current processor accepts evidence grouped at organization/person level. A grouped source reference does not prove support for every field. It preserves unknown commercial fields as empty and records imported values as unconfirmed. Its `pt`/`en` option translates headers and selected workflow values, not all source narratives, titles or status values.


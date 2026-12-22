# Who may do what

Depots are run by independent franchisees. Each one answers for its own customers, and the franchise contract forbids
showing them to another depot. This is checked every year by an outside auditor.

Roles: `clerk` and `manager` work for one depot; `backoffice` works for the network and may do everything below.

| Action | Pick-up depot | Return depot | Any other depot |
| --- | --- | --- | --- |
| See a rental (list or detail) | yes | yes | no |
| Book, record the pick-up, cancel | yes | no | no |
| Record the return | yes | yes | no |
| Issue or read the invoice | yes | no | no |

- A refused action is answered with 403. The list just leaves out what the reader may not see.
- When the return depot opens a rental picked up elsewhere, the audit log gets an entry `rental.viewed-by-return-depot`
  with the rental number as subject. The auditor asks for these entries.
- Closing reports: the depot itself.
- Creating or changing equipment: managers of the depot that owns it.
- Customer cards, statements and the invoice export: back office. Any staff member may create a customer.

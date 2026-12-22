# Architecture

`Api` -> `Services` -> `Domain`. The API is behind a gateway which signs staff in and passes who they are in the
`X-Staff-Id`, `X-Staff-Role` and `X-Staff-Depot` headers. It is not reachable any other way.

Life of a hire:

1. **Quote** (`POST /api/quotes`): nothing is stored.
2. **Booking** (`POST /api/rentals`): checks the stock, takes a deposit through `IDepositGateway`, stores the rental
   with the daily rate of that day, and plans the reminder.
3. **Pick-up**, then **return** (`POST /api/rentals/{id}/pickup`, `/return`). The return gives the deposit back.
4. **Invoice** (`POST /api/rentals/{id}/invoice`), once the rental is returned.

A rental can be cancelled until it is picked up. This gives the deposit back.

## Stock

A machine type (`Equipment`) belongs to one depot, which owns `UnitsOwned` of it. The units free over a period are the
lowest number free on any single day of the period, first and last day included. Rentals that are reserved or out count;
cancelled and returned ones do not. A depot never promises more units than it owns.

A booking that cannot be served is answered with 409, a deposit refused by the payment provider with 402.

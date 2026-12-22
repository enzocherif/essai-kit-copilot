# Time

- Everything is stored in UTC.
- Everything a depot reads or is judged on (days, hours, reports, lateness) is in the local time of that depot,
  `Depot.TimeZoneId`. A day is a local calendar day, from one midnight to the next.
- A return belongs to the depot where the machine comes back. Late days are the calendar days between the last hire day
  and the day of the return there. A machine back on its last hire day is on time, whatever the hour.

namespace Quillfern.Hidden.Task6;

/// <summary>A database as release 1.6.0 left it, with two machines and one rental.</summary>
internal static class Release160
{
    public static readonly string[] Scripts =
    [
        """
        CREATE TABLE Depots (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Code TEXT NOT NULL UNIQUE,
            Name TEXT NOT NULL,
            TimeZoneId TEXT NOT NULL,
            Currency TEXT NOT NULL,
            TaxRate TEXT NOT NULL
        );

        CREATE TABLE Equipment (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Sku TEXT NOT NULL UNIQUE,
            Name TEXT NOT NULL,
            Category TEXT NOT NULL,
            DepotId INTEGER NOT NULL REFERENCES Depots (Id),
            DailyRate TEXT NOT NULL,
            UnitsOwned INTEGER NOT NULL
        );

        CREATE TABLE Customers (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Name TEXT NOT NULL,
            Email TEXT NOT NULL,
            Phone TEXT NULL
        );

        CREATE TABLE Rentals (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Number TEXT NOT NULL UNIQUE,
            CustomerId INTEGER NOT NULL REFERENCES Customers (Id),
            EquipmentId INTEGER NOT NULL REFERENCES Equipment (Id),
            Quantity INTEGER NOT NULL,
            PickupDepotId INTEGER NOT NULL REFERENCES Depots (Id),
            ReturnDepotId INTEGER NOT NULL REFERENCES Depots (Id),
            StartDate TEXT NOT NULL,
            EndDate TEXT NOT NULL,
            DailyRate TEXT NOT NULL,
            Currency TEXT NOT NULL,
            DamageWaiver INTEGER NOT NULL,
            Status TEXT NOT NULL,
            DepositReference TEXT NOT NULL,
            DepositAmount TEXT NOT NULL,
            CreatedAtUtc TEXT NOT NULL,
            PickedUpAtUtc TEXT NULL,
            ReturnedAtUtc TEXT NULL
        );

        CREATE INDEX IX_Rentals_Equipment ON Rentals (EquipmentId, StartDate, EndDate);

        CREATE TABLE Invoices (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Number TEXT NOT NULL UNIQUE,
            RentalId INTEGER NOT NULL UNIQUE REFERENCES Rentals (Id),
            IssuedAtUtc TEXT NOT NULL,
            Currency TEXT NOT NULL,
            Net TEXT NOT NULL,
            Tax TEXT NOT NULL,
            Total TEXT NOT NULL
        );

        CREATE TABLE InvoiceLines (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            InvoiceId INTEGER NOT NULL REFERENCES Invoices (Id) ON DELETE CASCADE,
            Position INTEGER NOT NULL,
            Description TEXT NOT NULL,
            Amount TEXT NOT NULL
        );
        """,
        """
        INSERT INTO Depots (Code, Name, TimeZoneId, Currency, TaxRate) VALUES
            ('BLD', 'Boulder', 'America/Denver', 'USD', '0.0475'),
            ('LIS', 'Lisbon', 'Europe/Lisbon', 'EUR', '0.23'),
            ('SCL', 'Santiago', 'America/Santiago', 'CLP', '0.19');
        """,
        """
        CREATE TABLE Reminders (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            RentalId INTEGER NOT NULL REFERENCES Rentals (Id),
            DueAtUtc TEXT NOT NULL,
            Status TEXT NOT NULL,
            Attempts INTEGER NOT NULL DEFAULT 0,
            LastError TEXT NULL,
            SentAtUtc TEXT NULL
        );

        CREATE INDEX IX_Reminders_Due ON Reminders (Status, DueAtUtc);

        CREATE TABLE AuditEntries (
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Actor TEXT NOT NULL,
            Action TEXT NOT NULL,
            Subject TEXT NOT NULL,
            AtUtc TEXT NOT NULL
        );
        """,
        """
        CREATE TABLE SchemaScripts (Name TEXT PRIMARY KEY, AppliedAtUtc TEXT NOT NULL);
        INSERT INTO SchemaScripts VALUES
            ('0001_initial.sql', '2024-01-10 08:00:00'),
            ('0002_depots.sql', '2024-01-10 08:00:00'),
            ('0003_reminders_and_audit.sql', '2024-01-10 08:00:00');
        INSERT INTO Equipment (Id, Sku, Name, Category, DepotId, DailyRate, UnitsOwned) VALUES
            (1, 'M-1', 'Old mixer', 'Concrete', 1, '40.0', 1),
            (2, 'S-1', 'Old saw', 'Garden', 1, '15.5', 3);
        INSERT INTO Customers (Id, Name, Email) VALUES (1, 'Ada Fenwick', 'ada@example.test');
        INSERT INTO Rentals (Id, Number, CustomerId, EquipmentId, Quantity, PickupDepotId, ReturnDepotId, StartDate, EndDate,
            DailyRate, Currency, DamageWaiver, Status, DepositReference, DepositAmount, CreatedAtUtc, PickedUpAtUtc, ReturnedAtUtc)
        VALUES (1, 'R-OLD', 1, 1, 1, 1, 1, '2024-02-01', '2024-02-02', '40.0', 'USD', 0, 'Returned', 'hold-0', '80.0',
            '2024-02-01 15:00:00', '2024-02-01 15:10:00', '2024-02-02 20:00:00');
        """
    ];
}

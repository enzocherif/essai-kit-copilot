using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;

namespace Quillfern.Services.Data;

public class QuillfernDbContext(DbContextOptions<QuillfernDbContext> options) : DbContext(options)
{
    public DbSet<Depot> Depots => Set<Depot>();
    public DbSet<Equipment> Equipment => Set<Equipment>();
    public DbSet<Customer> Customers => Set<Customer>();
    public DbSet<Rental> Rentals => Set<Rental>();
    public DbSet<Invoice> Invoices => Set<Invoice>();
    public DbSet<Reminder> Reminders => Set<Reminder>();
    public DbSet<AuditEntry> AuditEntries => Set<AuditEntry>();

    protected override void ConfigureConventions(ModelConfigurationBuilder configurationBuilder)
    {
        configurationBuilder.Properties<DateTime>().HaveConversion<UtcDateTimeConverter>();
        configurationBuilder.Properties<RentalStatus>().HaveConversion<string>();
        configurationBuilder.Properties<ReminderStatus>().HaveConversion<string>();
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Rental>(rental =>
        {
            rental.HasOne(r => r.PickupDepot).WithMany().HasForeignKey(r => r.PickupDepotId);
            rental.HasOne(r => r.ReturnDepot).WithMany().HasForeignKey(r => r.ReturnDepotId);
        });

        modelBuilder.Entity<Invoice>(invoice =>
        {
            invoice.HasOne(i => i.Rental).WithOne().HasForeignKey<Invoice>(i => i.RentalId);
            invoice.HasMany(i => i.Lines).WithOne().HasForeignKey(l => l.InvoiceId);
        });

        modelBuilder.Entity<InvoiceLine>().ToTable("InvoiceLines");
    }
}

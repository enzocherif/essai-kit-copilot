using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Quillfern.Services.Audit;
using Quillfern.Services.Billing;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Customers;
using Quillfern.Services.Data;
using Quillfern.Services.Deposits;
using Quillfern.Services.Exports;
using Quillfern.Services.Reminders;
using Quillfern.Services.Rentals;

namespace Quillfern.Services;

public static class ServiceCollectionExtensions
{
    /// <summary>Everything except the database context and the options, which belong to the host.</summary>
    public static IServiceCollection AddQuillfernServices(this IServiceCollection services)
    {
        services.TryAddSingleton(TimeProvider.System);
        services.AddMemoryCache();
        services.AddSingleton<IDepositGateway, SandboxDepositGateway>();
        services.AddSingleton<INotificationSender, LogNotificationSender>();

        services.AddScoped<SchemaUpgrader>();
        services.AddScoped<IAuditLog, AuditLog>();
        services.AddScoped<CategoryCache>();
        services.AddScoped<IDepotService, DepotService>();
        services.AddScoped<IEquipmentService, EquipmentService>();
        services.AddScoped<IAvailabilityService, AvailabilityService>();
        services.AddScoped<IRentalService, RentalService>();
        services.AddScoped<ICustomerService, CustomerService>();
        services.AddScoped<IQuoteService, QuoteService>();
        services.AddScoped<IInvoiceService, InvoiceService>();
        services.AddScoped<IStatementService, StatementService>();
        services.AddScoped<IInvoiceExportService, InvoiceExportService>();
        services.AddScoped<IClosingReportService, ClosingReportService>();
        services.AddScoped<IReminderService, ReminderService>();
        return services;
    }
}

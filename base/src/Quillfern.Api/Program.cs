using System.Text.Json.Serialization;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Quillfern.Api.Auth;
using Quillfern.Api.Errors;
using Quillfern.Api.Workers;
using Quillfern.Services;
using Quillfern.Services.Data;
using Quillfern.Services.Reminders;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers().AddJsonOptions(options =>
    options.JsonSerializerOptions.Converters.Add(new JsonStringEnumConverter()));
builder.Services.AddProblemDetails();
builder.Services.AddExceptionHandler<ApiExceptionHandler>();
builder.Services.AddLocalization();

builder.Services.AddAuthentication(GatewayAuthenticationHandler.SchemeName)
    .AddScheme<AuthenticationSchemeOptions, GatewayAuthenticationHandler>(GatewayAuthenticationHandler.SchemeName, null);
builder.Services.AddAuthorization(options =>
{
    options.FallbackPolicy = new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build();
    options.AddPolicy(Policies.BackOffice, policy => policy.RequireRole(Policies.BackOfficeRole));
});

builder.Services.AddDbContext<QuillfernDbContext>((services, options) =>
    options.UseSqlite(services.GetRequiredService<IConfiguration>().GetConnectionString("Main")));
builder.Services.Configure<ReminderOptions>(builder.Configuration.GetSection(ReminderOptions.Section));
builder.Services.AddQuillfernServices();
builder.Services.AddHostedService<ReminderWorker>();

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    scope.ServiceProvider.GetRequiredService<SchemaUpgrader>().Upgrade();
}

string[] languages = ["en-US", "de-DE", "pt-PT"];
app.UseExceptionHandler();
app.UseRequestLocalization(new RequestLocalizationOptions()
    .SetDefaultCulture(languages[0])
    .AddSupportedCultures(languages)
    .AddSupportedUICultures(languages));
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.Run();

public partial class Program;

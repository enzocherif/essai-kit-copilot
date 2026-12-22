using System.Security.Claims;
using System.Text.Encodings.Web;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Options;
using Quillfern.Domain.Staff;

namespace Quillfern.Api.Auth;

/// <summary>Reads the staff member from the headers set by the gateway, see docs/architecture.md.</summary>
public sealed class GatewayAuthenticationHandler(
    IOptionsMonitor<AuthenticationSchemeOptions> options, ILoggerFactory logger, UrlEncoder encoder)
    : AuthenticationHandler<AuthenticationSchemeOptions>(options, logger, encoder)
{
    public const string SchemeName = "Gateway";
    public const string DepotClaim = "depot";

    protected override Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        var id = Request.Headers["X-Staff-Id"].ToString();
        if (id.Length == 0)
        {
            return Task.FromResult(AuthenticateResult.NoResult());
        }

        if (!Enum.TryParse<StaffRole>(Request.Headers["X-Staff-Role"].ToString(), ignoreCase: true, out var role))
        {
            return Task.FromResult(AuthenticateResult.Fail("Unknown role."));
        }

        var claims = new List<Claim> { new(ClaimTypes.NameIdentifier, id), new(ClaimTypes.Role, role.ToString()) };
        var depot = Request.Headers["X-Staff-Depot"].ToString();
        if (role != StaffRole.BackOffice)
        {
            if (depot.Length == 0)
            {
                return Task.FromResult(AuthenticateResult.Fail("Depot staff need a depot."));
            }

            claims.Add(new Claim(DepotClaim, depot));
        }

        var identity = new ClaimsIdentity(claims, SchemeName);
        return Task.FromResult(AuthenticateResult.Success(new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName)));
    }
}

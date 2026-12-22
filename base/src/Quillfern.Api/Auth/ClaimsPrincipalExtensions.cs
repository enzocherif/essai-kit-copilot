using System.Security.Claims;
using Quillfern.Domain.Staff;

namespace Quillfern.Api.Auth;

public static class ClaimsPrincipalExtensions
{
    public static StaffMember ToStaff(this ClaimsPrincipal user) => new(
        user.FindFirstValue(ClaimTypes.NameIdentifier) ?? throw new InvalidOperationException("Nobody is signed in."),
        Enum.Parse<StaffRole>(user.FindFirstValue(ClaimTypes.Role) ?? throw new InvalidOperationException("No role.")),
        user.FindFirstValue(GatewayAuthenticationHandler.DepotClaim));
}

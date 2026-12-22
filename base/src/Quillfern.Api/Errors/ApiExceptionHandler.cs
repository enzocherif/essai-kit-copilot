using Microsoft.AspNetCore.Diagnostics;
using Microsoft.AspNetCore.Mvc;
using Quillfern.Domain.Exceptions;

namespace Quillfern.Api.Errors;

/// <summary>Turns domain exceptions into problem responses. Anything else stays a 500.</summary>
public sealed class ApiExceptionHandler : IExceptionHandler
{
    public async ValueTask<bool> TryHandleAsync(HttpContext context, Exception exception, CancellationToken cancellationToken)
    {
        if (exception is not DomainException)
        {
            return false;
        }

        var status = exception switch
        {
            InvalidRequestException => StatusCodes.Status400BadRequest,
            DepositDeclinedException => StatusCodes.Status402PaymentRequired,
            AccessDeniedException => StatusCodes.Status403Forbidden,
            NotFoundException => StatusCodes.Status404NotFound,
            _ => StatusCodes.Status409Conflict
        };
        context.Response.StatusCode = status;
        await context.Response.WriteAsJsonAsync(
            new ProblemDetails { Status = status, Title = exception.Message }, cancellationToken);
        return true;
    }
}

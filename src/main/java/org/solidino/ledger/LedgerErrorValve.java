package org.solidino.ledger;

import java.io.IOException;
import java.io.Writer;

import jakarta.servlet.ServletException;

import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ErrorReportValve;
import org.apache.coyote.ActionCode;

/**
 * Replaces Tomcat's HTML error page for failures that never reach Spring MVC, such as a malformed
 * request line, invalid headers or an unsupported transfer coding. Keeps IR-6 and IR-7 true at the
 * connector boundary: JSON body, no-store, nosniff, stable code and no server or stack details.
 *
 * <p>It also closes a connection whose request body stalled (IR-11). Tomcat would otherwise try to
 * drain the unread body after the response and wait a second full idle timeout.
 */
public final class LedgerErrorValve extends ErrorReportValve {
    static final String CLOSE_WITHOUT_DRAINING = LedgerErrorValve.class.getName() + ".close";

    @Override
    public void invoke(Request request, Response response) throws IOException, ServletException {
        try {
            super.invoke(request, response);
        } finally {
            if (request.getAttribute(CLOSE_WITHOUT_DRAINING) != null) {
                request.getCoyoteRequest().action(ActionCode.DISABLE_SWALLOW_INPUT, null);
            }
        }
    }

    @Override
    protected void report(Request request, Response response, Throwable failure) {
        int status = response.getStatus();
        if (status < 400 || response.getContentWritten() > 0 || !response.setErrorReported()) {
            return;
        }
        String[] error = switch (status) {
            case 400 -> new String[] {"bad_request", "The request is malformed."};
            case 404 -> new String[] {"route_not_found", "Unknown route."};
            case 405 -> new String[] {"method_not_allowed", "Unsupported method."};
            case 408 -> new String[] {"request_timeout", "The request was not completed in time."};
            case 411 -> new String[] {"length_required", "Chunked framing is unsupported."};
            case 413 -> new String[] {"body_too_large", "Request exceeds 16384 bytes."};
            case 415 -> new String[] {"unsupported_media_type", "Expected UTF-8 application/json."};
            case 431 -> new String[] {"headers_too_large", "Request headers are too large."};
            case 501 -> new String[] {"not_implemented", "The request framing is not supported."};
            case 503 -> new String[] {"busy", "The ledger is busy. Retry the request."};
            case 505 -> new String[] {"http_version_not_supported", "Use HTTP/1.1."};
            default -> status < 500 ? new String[] {"bad_request", "The request was rejected."}
                    : new String[] {"internal_error", "An unexpected error occurred."};
        };
        try {
            response.setContentType("application/json");
            response.setCharacterEncoding("utf-8");
            response.setHeader("Cache-Control", "no-store");
            response.setHeader("X-Content-Type-Options", "nosniff");
            Writer writer = response.getReporter();
            if (writer != null) {
                writer.write("{\"error\":{\"code\":\"" + error[0] + "\",\"message\":\"" + error[1] + "\"}}");
                response.finishResponse();
            }
        } catch (IOException | IllegalStateException ignored) {
            // The connection is already unusable; Tomcat closes it.
        }
    }
}

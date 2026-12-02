package org.solidino.ledger;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.util.Map;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
final class LedgerHttpFilter extends OncePerRequestFilter {
    private final ObjectMapper mapper;
    LedgerHttpFilter(ObjectMapper mapper) { this.mapper = mapper; }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        response.setHeader("Cache-Control","no-store");
        response.setHeader("X-Content-Type-Options","nosniff");
        LedgerFailure error = null;
        if (request.getHeader("Transfer-Encoding") != null) error = new LedgerFailure(411,"length_required","Chunked framing is unsupported.");
        else if (request.getContentLengthLong()>16384) error = new LedgerFailure(413,"body_too_large","Request exceeds 16384 bytes.");
        else if (request.getQueryString()!=null) error = new LedgerFailure(400,"query_not_allowed","Query strings are unsupported.");
        else if ("GET".equals(request.getMethod()) && request.getContentLengthLong()>0)
            error = new LedgerFailure(400,"body_not_allowed","GET requires an empty body.");
        String allowed = allowedMethod(request.getRequestURI());
        if (error == null && allowed != null && !allowed.equals(request.getMethod())) {
            response.setHeader("Allow", allowed);
            error = new LedgerFailure(405,"method_not_allowed","Unsupported method.");
        }
        if (error == null) { chain.doFilter(request,response); return; }
        response.setStatus(error.status);
        response.setContentType("application/json");
        mapper.writeValue(response.getOutputStream(),Map.of("error",Map.of("code",error.code,"message",error.getMessage())));
    }

    private static String allowedMethod(String path) {
        return switch (path) {
            case "/users", "/wallets", "/transfers", "/admin/fund" -> "POST";
            case "/health", "/admin/reconcile" -> "GET";
            default -> {
                if (path.matches("/transfers/[^/]+/reversal")) yield "POST";
                yield path.matches("/wallets/[^/]+(?:/entries)?") ? "GET" : null;
            }
        };
    }
}

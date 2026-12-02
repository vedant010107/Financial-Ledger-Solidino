package org.solidino.ledger;

import java.util.Map;
import org.springframework.http.*;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.resource.NoResourceFoundException;

@RestControllerAdvice
final class LedgerErrors {
    private static Map<String,Object> error(String code,String message) {
        return Map.of("error",Map.of("code",code,"message",message));
    }
    @ExceptionHandler(LedgerFailure.class)
    ResponseEntity<?> domain(LedgerFailure e) {
        return ResponseEntity.status(e.status).body(error(e.code,e.getMessage()));
    }
    @ExceptionHandler(NoResourceFoundException.class)
    ResponseEntity<?> missing() {
        return ResponseEntity.status(404).body(error("route_not_found","Unknown route."));
    }
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    ResponseEntity<?> method(HttpRequestMethodNotSupportedException e) {
        return ResponseEntity.status(405).headers(e.getHeaders()).body(error("method_not_allowed","Unsupported method."));
    }
    @ExceptionHandler(Exception.class)
    ResponseEntity<?> unexpected() {
        return ResponseEntity.status(500).body(error("internal_error","An unexpected error occurred."));
    }
}

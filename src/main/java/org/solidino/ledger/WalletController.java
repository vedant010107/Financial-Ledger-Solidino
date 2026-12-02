package org.solidino.ledger;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.*;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
final class WalletController {
    private final WalletLedger ledger;
    private final ObjectReader reader;
    private final LedgerAudit audit;
    WalletController(WalletLedger ledger, ObjectMapper mapper, LedgerAudit audit) {
        this.ledger = ledger;
        this.audit = audit;
        reader = mapper.reader().with(JsonParser.Feature.STRICT_DUPLICATE_DETECTION)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    private JsonNode body(HttpServletRequest req, String... fields) throws IOException {
        String type = req.getContentType();
        if (type == null && req.getContentLengthLong() <= 0)
            throw new LedgerFailure(400,"invalid_fields","A JSON object is required.");
        if (type == null || !type.matches("(?i)application/json(?:\\s*;\\s*charset\\s*=\\s*(?:utf-8|\"utf-8\"))?\\s*"))
            throw new LedgerFailure(415,"unsupported_media_type","Expected UTF-8 application/json.");
        byte[] raw;
        try {
            raw=req.getInputStream().readNBytes(16385);
        } catch (IOException stalled) {
            // IR-11: the client stopped sending its declared body. Close instead of draining for another timeout.
            req.setAttribute(LedgerErrorValve.CLOSE_WITHOUT_DRAINING, Boolean.TRUE);
            throw new LedgerFailure(408,"request_timeout","The request body was not received in time.");
        }
        if (raw.length>16384) throw new LedgerFailure(413,"body_too_large","Request exceeds 16384 bytes.");
        JsonNode node;
        try {
            node=reader.readTree(StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(raw)).toString());
        } catch (IOException invalid) {
            throw new LedgerFailure(400,"invalid_json","Invalid UTF-8 or JSON object.");
        }
        if (node==null || !node.isObject() || node.size()!=fields.length
                || !Arrays.stream(fields).allMatch(node::has))
            throw new LedgerFailure(400,"invalid_fields","Unexpected or missing fields.");
        return node;
    }

    private String caller(HttpServletRequest req, boolean admin) {
        var values=Collections.list(req.getHeaders("Authorization"));
        if (values.size()!=1 || !values.get(0).regionMatches(true,0,"Bearer ",0,7))
            throw new LedgerFailure(401,"unauthorized","Supply one bearer credential.");
        return ledger.caller(values.get(0).substring(7),admin);
    }

    private static String key(HttpServletRequest req) {
        var values=Collections.list(req.getHeaders("Idempotency-Key"));
        if (values.size()!=1 || !values.get(0).matches("[!-~]{1,128}"))
            throw new LedgerFailure(400,"invalid_idempotency_key","Supply one valid retry key.");
        return values.get(0);
    }

    private static String id(String value) {
        if (value==null || !value.matches("(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"))
            throw new LedgerFailure(400,"invalid_id","Expected a UUID.");
        return UUID.fromString(value).toString();
    }

    private static long amount(JsonNode node) {
        if (!node.isIntegralNumber() || !node.canConvertToLong() || node.longValue()<=0)
            throw new LedgerFailure(400,"invalid_amount","Expected a positive integer in range.");
        return node.longValue();
    }

    @PostMapping("/users")
    ResponseEntity<?> register(HttpServletRequest req) throws IOException {
        JsonNode name=body(req,"name").get("name");
        return ResponseEntity.status(201).body(ledger.register(name.isTextual()?name.textValue():""));
    }

    @PostMapping("/wallets")
    ResponseEntity<?> create(HttpServletRequest req) throws IOException {
        String user=caller(req,false);
        JsonNode currency=body(req,"currency").get("currency");
        return ResponseEntity.status(201).body(ledger.create(user,currency.isTextual()?currency.textValue():""));
    }

    @GetMapping("/wallets/{wallet_id}")
    Object read(HttpServletRequest req,@PathVariable("wallet_id") String wallet) {
        return ledger.read(caller(req,false),id(wallet),false);
    }

    @GetMapping("/wallets/{wallet_id}/entries")
    Object history(HttpServletRequest req,@PathVariable("wallet_id") String wallet) {
        return ledger.read(caller(req,false),id(wallet),true);
    }

    @PostMapping("/admin/fund")
    ResponseEntity<byte[]> fund(HttpServletRequest req) throws IOException {
        String admin=caller(req,true);
        JsonNode data=body(req,"wallet_id","amount_minor");
        return posted(ledger.post(admin,key(req),null,id(data.get("wallet_id").textValue()),amount(data.get("amount_minor"))));
    }

    @PostMapping("/transfers")
    ResponseEntity<byte[]> transfer(HttpServletRequest req) throws IOException {
        String owner=caller(req,false);
        JsonNode data=body(req,"from_wallet_id","to_wallet_id","amount_minor");
        return posted(ledger.post(owner,key(req),id(data.get("from_wallet_id").textValue()),
                id(data.get("to_wallet_id").textValue()),amount(data.get("amount_minor"))));
    }

    @PostMapping("/transfers/{transaction_id}/reversal")
    ResponseEntity<byte[]> reverse(HttpServletRequest req,@PathVariable("transaction_id") String original) throws IOException {
        String admin = caller(req,true);
        if (req.getContentLengthLong() > 0) body(req);
        return posted(ledger.reverse(admin,key(req),id(original)));
    }

    @GetMapping("/admin/reconcile")
    Object reconcile(HttpServletRequest req) {
        caller(req,true);
        return audit.report();
    }

    private static ResponseEntity<byte[]> posted(WalletLedger.Posting result) {
        return ResponseEntity.status(201).contentType(MediaType.APPLICATION_JSON)
                .header("Idempotent-Replayed",Boolean.toString(result.replay())).body(result.body());
    }
}

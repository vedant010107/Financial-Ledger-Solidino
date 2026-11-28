package org.solidino.ledger;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.time.Instant;
import java.time.format.DateTimeFormatterBuilder;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
final class WalletLedger {
    record Posting(byte[] body, boolean replay) {}
    record Account(String id, String owner, String currency, long balance) {
        Map<String,Object> view() {
            return Map.of("wallet_id", id, "currency", currency, "balance_minor", balance);
        }
    }
    private final LedgerDatabase store;
    private final ObjectMapper mapper;

    WalletLedger(LedgerDatabase store, ObjectMapper mapper) {
        this.store = store;
        this.mapper = mapper;
    }

    private static byte[] hash(byte[] data) {
        try { return MessageDigest.getInstance("SHA-256").digest(data); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    private byte[] json(Object value) {
        try { return mapper.writeValueAsBytes(value); }
        catch (JsonProcessingException failure) { throw new IllegalStateException("Serialization failed", failure); }
    }

    private static LedgerFailure forbidden() {
        return new LedgerFailure(403, "forbidden", "This operation is not permitted.");
    }

    private static Account account(JdbcTemplate db, String id) {
        var accounts = db.query("SELECT id,owner_id,currency,balance_minor FROM accounts WHERE id=? AND owner_id IS NOT NULL",
                (rs,n) -> new Account(rs.getString(1),rs.getString(2),rs.getString(3),rs.getLong(4)), id);
        if (accounts.isEmpty()) throw new LedgerFailure(404, "wallet_not_found", "Unknown wallet.");
        return accounts.get(0);
    }

    Posting post(String caller, String key, String from, String to, long amount) {
        String operation = from == null ? "fund" : "transfer";
        var input = new TreeMap<String,Object>();
        input.put("operation",operation);
        input.put("amount_minor",amount);
        if (from == null) input.put("wallet_id",to);
        else {
            input.put("from_wallet_id",from);
            input.put("to_wallet_id",to);
        }
        byte[] fingerprint = hash(json(input));
        return store.write(db -> {
            var prior = db.query("SELECT fingerprint,response FROM retries WHERE caller=? AND operation=? AND retry_key=?",
                    (rs,n) -> {
                        if (!MessageDigest.isEqual(fingerprint,rs.getBytes(1))) {
                            throw new LedgerFailure(409,"idempotency_key_reused","Key already used with different input.");
                        }
                        return new Posting(rs.getBytes(2),true);
                    },caller,operation,key);
            if (!prior.isEmpty()) return prior.get(0);
            Account credit = account(db,to);
            Account debit;
            if (from == null) {
                debit = db.queryForObject("SELECT id,balance_minor FROM accounts WHERE currency=? AND owner_id IS NULL",
                        (rs,n) -> new Account(rs.getString(1),null,credit.currency(),rs.getLong(2)),credit.currency());
            } else {
                debit = account(db,from);
                if (!caller.equals(debit.owner())) throw forbidden();
                if (from.equals(to)) throw new LedgerFailure(400,"same_wallet","Wallets must be distinct.");
                if (!debit.currency().equals(credit.currency())) throw new LedgerFailure(400,"currency_mismatch","Wallet currencies differ.");
                if (debit.balance() < amount) throw new LedgerFailure(409,"insufficient_funds","Insufficient funds.");
            }
            long afterDebit;
            long afterCredit;
            try {
                afterDebit = Math.subtractExact(debit.balance(),amount);
                afterCredit = Math.addExact(credit.balance(),amount);
            } catch (ArithmeticException limit) {
                throw new LedgerFailure(409,"balance_limit_exceeded","Result exceeds the balance limit.");
            }
            String id = UUID.randomUUID().toString();
            long seq = db.queryForObject("SELECT coalesce(max(sequence),0)+1 FROM postings",Long.class);
            String prev = db.queryForObject("SELECT coalesce((SELECT digest FROM postings ORDER BY sequence DESC LIMIT 1),?)",
                    String.class,"0".repeat(64));
            String timestamp = new DateTimeFormatterBuilder().appendInstant(3).toFormatter().format(Instant.now());
            String digest = HexFormat.of().formatHex(hash(json(Arrays.asList(1,prev,seq,id,timestamp,operation,credit.currency(),
                    amount,null,List.of(debit.id(),amount),List.of(credit.id(),amount)))));
            db.update("INSERT INTO postings(sequence,id,kind,currency,amount_minor,posted_at,digest) VALUES(?,?,?,?,?,?,?)",
                    seq,id,operation,credit.currency(),amount,timestamp,digest);
            String entry = "INSERT INTO entries(posting_id,currency,amount_minor,account_id,side) VALUES(?,?,?,?,?)";
            db.update(entry,id,debit.currency(),amount,debit.id(),"debit");
            db.update(entry,id,credit.currency(),amount,credit.id(),"credit");
            db.update("UPDATE accounts SET balance_minor=? WHERE id=?",afterDebit,debit.id());
            db.update("UPDATE accounts SET balance_minor=? WHERE id=?",afterCredit,credit.id());
            byte[] result = json(from == null ? Map.of("transaction_id",id) :
                    Map.of("transaction_id",id,"from_balance_minor",afterDebit,"to_balance_minor",afterCredit));
            db.update("INSERT INTO retries VALUES(?,?,?,?,?,?,?)",caller,operation,key,fingerprint,id,201,result);
            return new Posting(result,false);
        });
    }
}

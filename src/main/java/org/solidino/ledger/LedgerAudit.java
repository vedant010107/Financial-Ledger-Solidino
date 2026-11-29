package org.solidino.ledger;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigInteger;
import java.security.MessageDigest;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Independently reconstruct the ledger from a single committed read snapshot. */
@Service
final class LedgerAudit {
    private final LedgerDatabase store;
    private final ObjectMapper mapper;

    LedgerAudit(LedgerDatabase store, ObjectMapper mapper) {
        this.store = store;
        this.mapper = mapper;
    }

    record Entry(String account, String side, String currency, long amount) {}
    record Tx(String id, long seq, String timestamp, String kind, String currency, long amount,
              String original, String digest) {}
    record Pair(Entry debit, Entry credit) {}
    record Account(String currency, boolean wallet, long cached) {}
    record Issue(String code, String affected_id) {}

    Map<String,Object> report() {
        return store.read(this::inspect);
    }

    private Map<String,Object> inspect(JdbcTemplate db) {
        var accounts = new TreeMap<String,Account>();
        db.query("SELECT id,currency,owner_id,balance_minor FROM accounts", rs -> {
            accounts.put(rs.getString(1),new Account(rs.getString(2),rs.getString(3)!=null,rs.getLong(4)));
        });
        var postings = db.query("SELECT id,sequence,posted_at,kind,currency,amount_minor,original_id,digest FROM postings ORDER BY sequence",
                (rs,n) -> new Tx(rs.getString(1),rs.getLong(2),rs.getString(3),rs.getString(4),
                        rs.getString(5),rs.getLong(6),rs.getString(7),rs.getString(8)));
        var issues = new LinkedHashSet<Issue>();
        var grouped = new HashMap<String,List<Entry>>();
        var balances = new HashMap<String,BigInteger>();
        var debits = new TreeMap<String,BigInteger>();
        var credits = new TreeMap<String,BigInteger>();
        db.query("SELECT posting_id,account_id,side,currency,amount_minor FROM entries", rs -> {
            String id = rs.getString(1);
            var e = new Entry(rs.getString(2),rs.getString(3),rs.getString(4),rs.getLong(5));
            grouped.computeIfAbsent(id,k -> new ArrayList<>()).add(e);
            Account account = accounts.get(e.account());
            if (account==null || !account.currency().equals(e.currency()))
                issues.add(new Issue("account_reference_or_currency",id));
            boolean debit = e.side().equals("debit");
            var amount = BigInteger.valueOf(e.amount());
            (debit ? debits : credits).merge(e.currency(),amount,BigInteger::add);
            balances.merge(e.account(),debit ? amount.negate() : amount,BigInteger::add);
        });
        long sequence = 0;
        String previous = "0".repeat(64);
        var pairs = new HashMap<String,Pair>();
        var seen = new HashMap<String,Tx>();
        var reversed = new HashSet<String>();
        for (Tx tx : postings) {
            if (tx.seq()!=++sequence) issues.add(new Issue("sequence_gap",tx.id()));
            var entries = grouped.getOrDefault(tx.id(),List.of());
            Entry debit = null;
            Entry credit = null;
            for (Entry e : entries) {
                if (e.side().equals("debit")) debit=e;
                if (e.side().equals("credit")) credit=e;
                if (e.amount()!=tx.amount() || e.amount()<=0 || !tx.currency().equals(e.currency()))
                    issues.add(new Issue("posting_mismatch",tx.id()));
            }
            if (entries.size()!=2 || debit==null || credit==null || debit.account().equals(credit.account())) {
                issues.add(new Issue("invalid_entry_pair",tx.id()));
            } else {
                if (!digest(tx,previous,debit,credit).equals(tx.digest()))
                    issues.add(new Issue("digest_mismatch",tx.id()));
                if (tx.kind().equals("reversal")) {
                    Pair source = pairs.get(tx.original());
                    Tx original = seen.get(tx.original());
                    if (original==null || original.kind().equals("reversal") || original.amount()!=tx.amount()
                            || !original.currency().equals(tx.currency()) || !reversed.add(tx.original())
                            || source==null || !source.credit().account().equals(debit.account())
                            || !source.debit().account().equals(credit.account()))
                        issues.add(new Issue("invalid_reversal",tx.id()));
                }
                pairs.put(tx.id(),new Pair(debit,credit));
            }
            seen.put(tx.id(),tx);
            previous=tx.digest();
        }
        grouped.keySet().stream().filter(id -> !seen.containsKey(id))
                .forEach(id -> issues.add(new Issue("orphan_entries",id)));
        var rows = new ArrayList<Map<String,Object>>();
        var currencies = new TreeSet<String>();
        accounts.forEach((id,account) -> {
            currencies.add(account.currency());
            var calculated = balances.getOrDefault(id,BigInteger.ZERO);
            if (!calculated.equals(BigInteger.valueOf(account.cached()))) issues.add(new Issue("balance_mismatch",id));
            if (account.wallet() && (calculated.signum()<0 || account.cached()<0)) issues.add(new Issue("negative_balance",id));
            rows.add(Map.of("account_id",id,"cached_minor",account.cached(),"recomputed_minor",calculated.toString()));
        });
        currencies.addAll(debits.keySet());
        currencies.addAll(credits.keySet());
        var totals = new ArrayList<Map<String,String>>();
        for (String currency : currencies) {
            var debit = debits.getOrDefault(currency,BigInteger.ZERO);
            var credit = credits.getOrDefault(currency,BigInteger.ZERO);
            if (!debit.equals(credit)) issues.add(new Issue("currency_imbalance",currency));
            totals.add(Map.of("currency",currency,"debits_minor",debit.toString(),"credits_minor",credit.toString()));
        }
        db.query("PRAGMA foreign_key_check", rs -> {
            issues.add(new Issue("broken_reference",rs.getString(1)+"/"+rs.getLong(2)));
        });
        long entries = grouped.values().stream().mapToLong(List::size).sum();
        return Map.of("ok",issues.isEmpty(),"issues",issues,"balances",rows,"totals",totals,
                "checked",Map.of("accounts",accounts.size(),"postings",postings.size(),"entries",entries));
    }

    private String digest(Tx tx, String previous, Entry debit, Entry credit) {
        var data = Arrays.asList(1,previous,tx.seq(),tx.id(),tx.timestamp(),tx.kind(),tx.currency(),
                tx.amount(),tx.original(),List.of(debit.account(),debit.amount()),List.of(credit.account(),credit.amount()));
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(mapper.writeValueAsBytes(data)));
        } catch (java.security.NoSuchAlgorithmException | com.fasterxml.jackson.core.JsonProcessingException failure) {
            throw new IllegalStateException("Cannot verify audit digest",failure);
        }
    }
}

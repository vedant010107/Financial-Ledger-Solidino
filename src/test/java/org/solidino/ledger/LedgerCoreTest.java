package org.solidino.ledger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.assertj.core.api.ThrowableAssert;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.dao.DataAccessException;

/**
 * TQ-1 unit and TQ-2 database-integration tests for the posting service on a fresh SQLite file.
 * HTTP framing, authorization and concurrency are covered by the loopback suites under tools/.
 */
class LedgerCoreTest {
    private static final String ADMIN = "unit-test-administrator-credential";

    @TempDir
    Path directory;
    private SqliteLedgerDatabase store;
    private WalletLedger ledger;
    private LedgerAudit audit;
    private final ObjectMapper mapper = new ObjectMapper();

    @BeforeEach
    void openFreshLedger() throws Exception {
        store = new SqliteLedgerDatabase(directory.resolve("unit.db").toString());
        ledger = new WalletLedger(store, mapper, ADMIN);
        audit = new LedgerAudit(store, mapper);
    }

    private String user(String name) {
        return ledger.caller(ledger.register(name).get("token"), false);
    }

    private String wallet(String owner, String currency) {
        return (String) ledger.create(owner, currency).get("wallet_id");
    }

    private long balance(String owner, String wallet) {
        @SuppressWarnings("unchecked")
        Map<String, Object> view = (Map<String, Object>) ledger.read(owner, wallet, false);
        return ((Number) view.get("balance_minor")).longValue();
    }

    private int count(String table) {
        return store.read(db -> db.queryForObject("SELECT count(*) FROM " + table, Integer.class));
    }

    private static void rejects(String code, ThrowableAssert.ThrowingCallable action) {
        assertThatThrownBy(action).isInstanceOfSatisfying(LedgerFailure.class,
                failure -> assertThat(failure.code).isEqualTo(code));
    }

    @Test
    void retryReplaysExactBytesAndRejectsChangedInput() {
        String asha = user("Asha");
        String ben = user("Ben");
        String a = wallet(asha, "INR");
        String b = wallet(ben, "INR");
        ledger.post("administrator", "fund", null, a, 10_000);

        WalletLedger.Posting first = ledger.post(asha, "K", a, b, 3_000);
        WalletLedger.Posting again = ledger.post(asha, "K", a, b, 3_000);
        assertThat(first.replay()).isFalse();
        assertThat(again.replay()).isTrue();
        assertThat(again.body()).isEqualTo(first.body());
        assertThat(balance(asha, a)).isEqualTo(7_000);
        assertThat(count("postings")).isEqualTo(2);

        rejects("idempotency_key_reused", () -> ledger.post(asha, "K", a, b, 4_000));
        // Retry identity is scoped to caller and operation: the same key text elsewhere is independent.
        assertThat(ledger.post("administrator", "K", null, a, 1).replay()).isFalse();
        assertThat(count("postings")).isEqualTo(3);
    }

    @Test
    void failedRequestRollsBackAndLeavesKeyReusable() {
        String asha = user("Asha");
        String a = wallet(asha, "INR");
        String b = wallet(user("Ben"), "INR");
        rejects("insufficient_funds", () -> ledger.post(asha, "spend", a, b, 1));
        assertThat(count("retries")).isZero();

        ledger.post("administrator", "fund", null, a, 1);
        assertThat(ledger.post(asha, "spend", a, b, 1).replay()).isFalse();

        // A failure after the first write of a transaction leaves nothing behind (TQ-2).
        int users = count("users");
        assertThatThrownBy(() -> store.write(db -> {
            db.update("INSERT INTO users VALUES(?,?,?)", "00000000-0000-4000-8000-000000000000", "Ghost",
                    new byte[32]);
            throw new IllegalStateException("injected failure");
        })).isInstanceOf(IllegalStateException.class);
        assertThat(count("users")).isEqualTo(users);
    }

    @Test
    void checkedArithmeticRejectsOverflowWithoutPartialEffect() {
        String owner = user("Max");
        String usd = wallet(owner, "USD");
        String other = wallet(user("Other"), "USD");
        ledger.post("administrator", "max", null, usd, Long.MAX_VALUE);
        rejects("balance_limit_exceeded", () -> ledger.post("administrator", "one-more", null, usd, 1));
        // The clearing account would pass Long.MIN_VALUE.
        rejects("balance_limit_exceeded", () -> ledger.post("administrator", "clearing", null, other, Long.MAX_VALUE));
        assertThat(count("postings")).isEqualTo(1);
        assertThat(balance(owner, usd)).isEqualTo(Long.MAX_VALUE);
        assertThat(audit.report().get("ok")).isEqualTo(true);
    }

    @Test
    void committedRecordsAreImmutable() {
        String a = wallet(user("Asha"), "INR");
        ledger.post("administrator", "fund", null, a, 500);
        for (String statement : List.of("UPDATE postings SET amount_minor=1", "DELETE FROM postings",
                "UPDATE entries SET amount_minor=1", "DELETE FROM entries",
                "UPDATE retries SET status=201", "DELETE FROM retries",
                // REPLACE resolves a conflict by deleting the old row; it must not bypass the triggers.
                "INSERT OR REPLACE INTO postings SELECT sequence,id,kind,currency,amount_minor,"
                        + "'2000-01-01T00:00:00.000Z',original_id,digest FROM postings",
                "REPLACE INTO entries SELECT * FROM entries",
                "INSERT OR REPLACE INTO retries SELECT caller,operation,retry_key,fingerprint,posting_id,status,"
                        + "X'00' FROM retries")) {
            assertThatThrownBy(() -> store.write(db -> db.update(statement)))
                    .as(statement).isInstanceOf(DataAccessException.class);
        }
        assertThat(count("entries")).isEqualTo(2);
    }

    @Test
    void reversalRestoresBalancesOnceAndReconciles() {
        String asha = user("Asha");
        String ben = user("Ben");
        String a = wallet(asha, "INR");
        String b = wallet(ben, "INR");
        ledger.post("administrator", "fund", null, a, 10_000);
        String transfer = transactionId(ledger.post(asha, "t", a, b, 5_000));

        String inverse = transactionId(ledger.reverse("administrator", "undo", transfer));
        assertThat(balance(asha, a)).isEqualTo(10_000);
        assertThat(balance(ben, b)).isZero();
        rejects("already_reversed", () -> ledger.reverse("administrator", "undo-again", transfer));
        rejects("reversal_of_reversal", () -> ledger.reverse("administrator", "undo-inverse", inverse));

        Map<String, Object> report = audit.report();
        assertThat(report.get("ok")).isEqualTo(true);
        assertThat((java.util.Collection<?>) report.get("issues")).isEmpty();
        // Every posting is balanced: one debit and one credit of equal amount (FR-1.2, BR-1).
        int unbalanced = store.read(db -> db.queryForObject(
                "SELECT count(*) FROM postings p WHERE (SELECT sum(CASE side WHEN 'debit' THEN amount_minor ELSE -amount_minor END)"
                        + " FROM entries e WHERE e.posting_id=p.id) <> 0", Integer.class));
        assertThat(unbalanced).isZero();
    }

    @Test
    void tamperedBalanceIsReported() {
        String a = wallet(user("Asha"), "INR");
        ledger.post("administrator", "fund", null, a, 100);
        store.write(db -> db.update("UPDATE accounts SET balance_minor=balance_minor+1 WHERE id=?", a));
        Map<String, Object> report = audit.report();
        assertThat(report.get("ok")).isEqualTo(false);
        assertThat(report.get("issues").toString()).contains("balance_mismatch").contains(a);
    }

    private String transactionId(WalletLedger.Posting posting) {
        try {
            return mapper.readTree(new String(posting.body(), StandardCharsets.UTF_8)).get("transaction_id").asText();
        } catch (java.io.IOException failure) {
            throw new IllegalStateException(failure);
        }
    }
}

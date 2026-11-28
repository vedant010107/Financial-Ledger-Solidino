package org.solidino.ledger;

import java.util.function.Function;
import org.springframework.jdbc.core.JdbcTemplate;

interface LedgerDatabase {
    <T> T read(Function<JdbcTemplate, T> action);
    <T> T write(Function<JdbcTemplate, T> action);
}

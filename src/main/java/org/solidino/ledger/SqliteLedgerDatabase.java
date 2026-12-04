package org.solidino.ledger;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.*;
import java.sql.*;
import java.util.*;
import java.util.function.Function;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.SingleConnectionDataSource;
import org.springframework.stereotype.Repository;

@Repository
class SqliteLedgerDatabase implements LedgerDatabase {
    private final String url;

    SqliteLedgerDatabase(@Value("${ledger.db-path:ledger.db}") String location) throws IOException, SQLException {
        Path file = Path.of(location).toAbsolutePath();
        Path directory = file.getParent();
        if (!Files.exists(directory) && directory.getFileSystem().supportedFileAttributeViews().contains("posix")) {
            // IR-1: a data directory created by the service is private to the operator.
            // An existing directory (for example the working directory) is left unchanged.
            Files.createDirectories(directory, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rwx------")));
        } else {
            Files.createDirectories(directory);
        }
        try {
            Files.createFile(file);
        } catch (FileAlreadyExistsException existing) {
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) throw existing;
        }
        if (Files.getFileAttributeView(file, PosixFileAttributeView.class) != null) {
            Files.setPosixFilePermissions(file, PosixFilePermissions.fromString("rw-------"));
        } else {
            AclFileAttributeView acl = Files.getFileAttributeView(file, AclFileAttributeView.class);
            if (acl != null) {
                UserPrincipal operator = file.getFileSystem().getUserPrincipalLookupService()
                        .lookupPrincipalByName(System.getProperty("user.name"));
                acl.setAcl(List.of(AclEntry.newBuilder().setPrincipal(operator).setType(AclEntryType.ALLOW)
                        .setPermissions(EnumSet.allOf(AclEntryPermission.class)).build()));
            }
        }
        url = "jdbc:sqlite:" + file;
        try (Connection c = DriverManager.getConnection(url); Statement statement = c.createStatement()) {
            statement.execute("PRAGMA journal_mode=WAL");
        }
        String ddl = new ClassPathResource("schema.sql").getContentAsString(StandardCharsets.UTF_8);
        write(db -> {
            int version = db.queryForObject("PRAGMA user_version", Integer.class);
            if (version == 1) return null;
            if (version != 0) throw new IllegalStateException("Unsupported ledger schema");
            StringBuilder sql = new StringBuilder();
            for (String line : ddl.lines().toList()) {
                if (line.isBlank() || line.startsWith("--")) continue;
                sql.append(line).append(' ');
                if (line.endsWith(";")) {
                    db.execute(sql.toString());
                    sql.setLength(0);
                }
            }
            for (String currency : List.of("INR", "USD", "EUR")) {
                db.update("INSERT INTO accounts(id,currency) VALUES(?,?)", UUID.randomUUID().toString(), currency);
            }
            db.execute("PRAGMA user_version=1");
            return null;
        });
    }

    public <T> T read(Function<JdbcTemplate, T> action) { return transaction(false, action); }
    public <T> T write(Function<JdbcTemplate, T> action) { return transaction(true, action); }

    private <T> T transaction(boolean write, Function<JdbcTemplate, T> action) {
        try (Connection connection = DriverManager.getConnection(url); Statement sql = connection.createStatement()) {
            sql.execute("PRAGMA busy_timeout=5000");
            sql.execute("PRAGMA foreign_keys=ON");
            // FR-4: REPLACE deletes the conflicting row; with recursive triggers the immutability
            // triggers fire for that delete too, so INSERT OR REPLACE cannot overwrite history.
            sql.execute("PRAGMA recursive_triggers=ON");
            sql.execute("PRAGMA synchronous=FULL");
            sql.execute(write ? "BEGIN IMMEDIATE" : "BEGIN");
            try {
                // BEGIN IMMEDIATE acquired the write reservation; never start another five-second wait.
                sql.execute("PRAGMA busy_timeout=0");
                JdbcTemplate db = new JdbcTemplate(new SingleConnectionDataSource(connection, true));
                T result = action.apply(db);
                sql.execute("COMMIT");
                return result;
            } catch (RuntimeException | SQLException failure) {
                sql.execute("ROLLBACK");
                throw failure;
            }
        } catch (SQLException failure) {
            if ((failure.getErrorCode() & 255) == 5 || (failure.getErrorCode() & 255) == 6) {
                throw new LedgerFailure(503, "busy", "The ledger is busy. Retry the request.");
            }
            throw new IllegalStateException("Ledger transaction failed", failure);
        }
    }
}

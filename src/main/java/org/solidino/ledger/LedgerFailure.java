package org.solidino.ledger;

final class LedgerFailure extends RuntimeException {
    private static final long serialVersionUID = 1L;
    final int status;
    final String code;

    LedgerFailure(int status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}

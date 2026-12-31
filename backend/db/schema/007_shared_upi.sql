-- The fraud check counts the accounts that are paid into one UPI ID.
ALTER TABLE workers ADD KEY ix_workers_upi (upi_id);

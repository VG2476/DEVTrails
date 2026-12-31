-- What a message was built from, so it can be drawn as a card, and where Telegram put it, so it can be edited.
ALTER TABLE messages ADD COLUMN data JSON NULL, ADD COLUMN provider_id BIGINT NULL, ADD KEY ix_message_provider (phone, provider_id);
-- panel_id is the one message that menus and forms keep editing.
ALTER TABLE telegram_links ADD COLUMN name VARCHAR(80) NULL, ADD COLUMN panel_id BIGINT NULL;

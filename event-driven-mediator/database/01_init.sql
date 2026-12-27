-- ============================================
-- Database
-- ============================================

CREATE DATABASE IF NOT EXISTS order_system
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE order_system;


-- ============================================
-- Tables
-- ============================================

CREATE TABLE IF NOT EXISTS orders (
    id VARCHAR(36) NOT NULL,
    ordered_date DATE NOT NULL,
    status ENUM(
        'PENDING',
        'AWAITING_PAYMENT',
        'PROCESSING_PAYMENT',
        'PREPARING_SHIPMENT',
        'SHIPPED',
        'ERROR'
    ) NOT NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS products (
    id VARCHAR(36) NOT NULL,
    name VARCHAR(255) NOT NULL,
    amount INT NOT NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS order_items (
    order_id VARCHAR(36) NOT NULL,
    product_id VARCHAR(36) NOT NULL,
    count INT NOT NULL,
    price INT NOT NULL,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS payments (
    payment_id VARCHAR(36) NOT NULL,
    order_id VARCHAR(36) NOT NULL,
    paid_date DATE DEFAULT NULL,
    PRIMARY KEY (payment_id),
    UNIQUE (order_id),
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS ships (
    ship_id VARCHAR(36) NOT NULL,
    order_id VARCHAR(36) NOT NULL,
    shipped_date DATE DEFAULT NULL,
    PRIMARY KEY (ship_id),
    UNIQUE (order_id),
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS inventories (
    product_id VARCHAR(36) NOT NULL,
    stock_count INT NOT NULL,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS order_operation_history (
    operation_id VARCHAR(36) NOT NULL,
    operation VARCHAR(255) NOT NULL,
    order_id VARCHAR(36) NOT NULL,
    PRIMARY KEY (operation_id, operation),
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS inventory_histories (
    operation_id VARCHAR(36) NOT NULL,
    operation VARCHAR(255) NOT NULL,
    PRIMARY KEY (operation_id, operation)
) ENGINE=InnoDB;

-- ============================================
-- Users
-- ============================================

CREATE USER IF NOT EXISTS 'api_user'@'%'
    IDENTIFIED BY 'api_password';

CREATE USER IF NOT EXISTS 'order_user'@'%'
    IDENTIFIED BY 'order_password';

CREATE USER IF NOT EXISTS 'inventory_user'@'%'
    IDENTIFIED BY 'inventory_password';

CREATE USER IF NOT EXISTS 'payment_user'@'%'
    IDENTIFIED BY 'payment_password';

CREATE USER IF NOT EXISTS 'ship_user'@'%'
    IDENTIFIED BY 'ship_password';


-- ============================================
-- Permissions: API
-- ============================================

GRANT SELECT
    ON order_system.*
    TO 'api_user'@'%';


-- ============================================
-- Permissions: Order
-- ============================================

GRANT SELECT, INSERT, UPDATE
    ON order_system.orders
    TO 'order_user'@'%';

GRANT SELECT, INSERT, UPDATE
    ON order_system.order_items
    TO 'order_user'@'%';

GRANT SELECT
    ON order_system.products
    TO 'order_user'@'%';

GRANT SELECT, INSERT
    ON order_system.order_operation_history
    TO 'order_user'@'%';


-- ============================================
-- Permissions: Inventory
-- ============================================

GRANT SELECT, INSERT, UPDATE
    ON order_system.inventories
    TO 'inventory_user'@'%';

GRANT SELECT, INSERT, UPDATE
    ON order_system.inventory_histories
    TO 'inventory_user'@'%';


-- ============================================
-- Permissions: Payment
-- ============================================

GRANT SELECT, INSERT, UPDATE
    ON order_system.payments
    TO 'payment_user'@'%';


-- ============================================
-- Permissions: Ship
-- ============================================

GRANT SELECT, INSERT, UPDATE
    ON order_system.ships
    TO 'ship_user'@'%';
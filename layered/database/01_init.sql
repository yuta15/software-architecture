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


CREATE TABLE IF NOT EXISTS inventories (
    product_id VARCHAR(36) NOT NULL,
    stock_count INT NOT NULL,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;

-- ============================================
-- Users
-- ============================================

CREATE USER IF NOT EXISTS 'api_user'@'%'
    IDENTIFIED BY 'api_password';

-- ============================================
-- Permissions: API
-- ============================================

GRANT SELECT, INSERT, UPDATE
    ON order_system.*
    TO 'api_user'@'%';

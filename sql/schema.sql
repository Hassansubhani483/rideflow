-- ============================================================
--  RideFlow — Complete Database DDL
--  Course  : Database Systems Lab (AI & DS) — Spring 2026
--  Tool    : MySQL Workbench
--  Charset : utf8mb4
-- ============================================================
--
--  RELATIONAL SCHEMA (12 tables)
--  ─────────────────────────────────────────────────────────
--   1.  USER           (user_id, full_name, email, phone,
--                       password_hash, role, account_status,
--                       registration_date)
--
--   2.  RIDER          (rider_id[FK→USER], wallet_balance,
--                       total_rides, avg_rating)
--
--   3.  DRIVER         (driver_id[FK→USER], license_no, cnic,
--                       verify_status, avail_status,
--                       total_trips, avg_rating)
--
--   4.  ADMIN          (admin_id[FK→USER], access_level,
--                       last_login)
--
--   5.  VEHICLE        (vehicle_id, driver_id[FK→DRIVER],
--                       make, model, year, color,
--                       license_plate, vehicle_type,
--                       v_verify_status)
--
--   6.  FARE_RULE      (fare_rule_id, vehicle_type, base_rate,
--                       per_km_rate, per_min_rate, surge_mult)
--
--   7.  RIDE           (ride_id, rider_id[FK→RIDER],
--                       driver_id[FK→DRIVER],
--                       vehicle_id[FK→VEHICLE],
--                       fare_rule_id[FK→FARE_RULE],
--                       pickup_loc, dropoff_loc, ride_status,
--                       fare, distance_km, duration_min,
--                       scheduled_at, created_at)
--
--   8.  RIDE_HISTORY   (history_id, ride_id[FK→RIDE],
--                       archived_at, cancellation_reason)
--
--   9.  PROMO_CODE     (promo_id, code, discount_pct,
--                       valid_until, max_uses)
--
--  10.  PAYMENT        (payment_id, ride_id[FK→RIDE],
--                       promo_id[FK→PROMO_CODE], amount,
--                       pay_method, pay_status, txn_date,
--                       promo_discount)
--
--  11.  RATING         (rating_id, ride_id[FK→RIDE],
--                       rated_by, rated_user_id[FK→USER],
--                       score, comment, rated_at)
--
--  12.  DRIVER_EARNINGS(earn_id, driver_id[FK→DRIVER],
--                       ride_id[FK→RIDE], gross_earn,
--                       commission_pct, net_earn[derived],
--                       payout_status, period)
-- ============================================================

-- ── Drop & recreate database ──────────────────────────────
DROP DATABASE IF EXISTS rideflow;
CREATE DATABASE rideflow
    CHARACTER SET  utf8mb4
    COLLATE        utf8mb4_unicode_ci;

USE rideflow;

-- Enforce FK checks during construction
SET FOREIGN_KEY_CHECKS = 1;


-- ============================================================
-- TABLE 1 : USER  (Supertype — all roles share this base)
-- ============================================================
CREATE TABLE USER (
    user_id           INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    full_name         VARCHAR(100)  NOT NULL,
    email             VARCHAR(150)  NOT NULL,
    phone             VARCHAR(20)   NOT NULL,
    password_hash     VARCHAR(255)  NOT NULL,
    role              ENUM('Rider','Driver','Admin','SuperAdmin')
                                    NOT NULL,
    account_status    ENUM('Active','Suspended','Banned')
                                    NOT NULL DEFAULT 'Active',
    registration_date DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_user          PRIMARY KEY (user_id),
    CONSTRAINT uq_user_email    UNIQUE      (email),
    CONSTRAINT uq_user_phone    UNIQUE      (phone),
    CONSTRAINT chk_user_email   CHECK       (email LIKE '%_@_%._%')
);


-- ============================================================
-- TABLE 2 : RIDER  (Subtype of USER)
--   rider_id is both PK and FK → USER.user_id (shared-PK pattern)
-- ============================================================
CREATE TABLE RIDER (
    rider_id        INT UNSIGNED   NOT NULL,       -- shared PK from USER
    wallet_balance  DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    total_rides     INT UNSIGNED   NOT NULL DEFAULT 0,
    -- avg_rating is DERIVED (computed by trigger from RATING table)
    avg_rating      DECIMAL(3,2)   NULL,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_rider         PRIMARY KEY (rider_id),
    CONSTRAINT fk_rider_user    FOREIGN KEY (rider_id)
                                    REFERENCES USER(user_id)
                                    ON DELETE CASCADE
                                    ON UPDATE CASCADE,
    CONSTRAINT chk_rider_wallet CHECK (wallet_balance >= 0.00),
    CONSTRAINT chk_rider_rating CHECK (avg_rating IS NULL
                                    OR avg_rating BETWEEN 1.00 AND 5.00)
);


-- ============================================================
-- TABLE 3 : DRIVER  (Subtype of USER)
-- ============================================================
CREATE TABLE DRIVER (
    driver_id       INT UNSIGNED   NOT NULL,
    license_no      VARCHAR(50)    NOT NULL,
    cnic            VARCHAR(20)    NOT NULL,
    verify_status   ENUM('Pending','Verified','Rejected')
                                   NOT NULL DEFAULT 'Pending',
    avail_status    ENUM('Online','Offline','OnTrip')
                                   NOT NULL DEFAULT 'Offline',
    total_trips     INT UNSIGNED   NOT NULL DEFAULT 0,
    -- avg_rating is DERIVED (computed by trigger from RATING table)
    avg_rating      DECIMAL(3,2)   NULL,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_driver          PRIMARY KEY (driver_id),
    CONSTRAINT fk_driver_user     FOREIGN KEY (driver_id)
                                      REFERENCES USER(user_id)
                                      ON DELETE CASCADE
                                      ON UPDATE CASCADE,
    CONSTRAINT uq_driver_license  UNIQUE (license_no),
    CONSTRAINT uq_driver_cnic     UNIQUE (cnic),
    CONSTRAINT chk_driver_rating  CHECK (avg_rating IS NULL
                                      OR avg_rating BETWEEN 1.00 AND 5.00),
    CONSTRAINT chk_cnic_format    CHECK (CHAR_LENGTH(cnic) = 15)  -- e.g. 12345-6789012-3
);


-- ============================================================
-- TABLE 4 : ADMIN  (Subtype of USER)
-- ============================================================
CREATE TABLE ADMIN (
    admin_id        INT UNSIGNED    NOT NULL,
    access_level    TINYINT UNSIGNED NOT NULL DEFAULT 1,
    last_login      DATETIME        NULL,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_admin          PRIMARY KEY (admin_id),
    CONSTRAINT fk_admin_user     FOREIGN KEY (admin_id)
                                     REFERENCES USER(user_id)
                                     ON DELETE CASCADE
                                     ON UPDATE CASCADE,
    -- Level 1 = Admin, 2 = Senior Admin, 3 = Super Admin
    CONSTRAINT chk_access_level  CHECK (access_level BETWEEN 1 AND 3)
);


-- ============================================================
-- TABLE 5 : VEHICLE
--   One driver can own/register multiple vehicles (1 : N)
-- ============================================================
CREATE TABLE VEHICLE (
    vehicle_id      INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    driver_id       INT UNSIGNED    NOT NULL,
    make            VARCHAR(50)     NOT NULL,
    model           VARCHAR(50)     NOT NULL,
    year            YEAR            NOT NULL,
    color           VARCHAR(30)     NOT NULL,
    license_plate   VARCHAR(20)     NOT NULL,
    vehicle_type    ENUM('Economy','Premium','Bike')
                                    NOT NULL,
    v_verify_status ENUM('Pending','Verified','Rejected')
                                    NOT NULL DEFAULT 'Pending',

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_vehicle           PRIMARY KEY (vehicle_id),
    CONSTRAINT fk_vehicle_driver    FOREIGN KEY (driver_id)
                                        REFERENCES DRIVER(driver_id)
                                        ON DELETE CASCADE
                                        ON UPDATE CASCADE,
    CONSTRAINT uq_vehicle_plate     UNIQUE (license_plate),
    CONSTRAINT chk_vehicle_year     CHECK (year >= 1990
                                        AND year <= 2027)
);


-- ============================================================
-- TABLE 6 : FARE_RULE
--   Declared before RIDE so RIDE can reference it via FK.
--   Each vehicle type can have different pricing rules.
-- ============================================================
CREATE TABLE FARE_RULE (
    fare_rule_id    INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    vehicle_type    ENUM('Economy','Premium','Bike')
                                    NOT NULL,
    base_rate       DECIMAL(8,2)    NOT NULL,
    per_km_rate     DECIMAL(8,2)    NOT NULL,
    per_min_rate    DECIMAL(8,2)    NOT NULL,
    -- Surge multiplier: 1.00 = no surge, 2.50 = 2.5× surge
    surge_mult      DECIMAL(4,2)    NOT NULL DEFAULT 1.00,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_fare_rule     PRIMARY KEY (fare_rule_id),
    CONSTRAINT uq_fare_vtype    UNIQUE (vehicle_type),          -- one rule per type
    CONSTRAINT chk_base_rate    CHECK (base_rate    >= 0.00),
    CONSTRAINT chk_per_km_rate  CHECK (per_km_rate  >= 0.00),
    CONSTRAINT chk_per_min_rate CHECK (per_min_rate >= 0.00),
    CONSTRAINT chk_surge_mult   CHECK (surge_mult   >= 1.00)
);


-- ============================================================
-- TABLE 7 : RIDE  (Core module)
--   Tracks full trip lifecycle via ride_status.
--   driver_id / vehicle_id are NULL until a driver accepts.
-- ============================================================
CREATE TABLE RIDE (
    ride_id         INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    rider_id        INT UNSIGNED    NOT NULL,
    driver_id       INT UNSIGNED    NULL,   -- assigned on acceptance
    vehicle_id      INT UNSIGNED    NULL,   -- assigned on acceptance
    fare_rule_id    INT UNSIGNED    NULL,   -- set when driver accepts

    pickup_loc      VARCHAR(255)    NOT NULL,
    dropoff_loc     VARCHAR(255)    NOT NULL,
    ride_status     ENUM('Requested',
                         'Accepted',
                         'DriverEnRoute',
                         'InProgress',
                         'Completed',
                         'Cancelled')       NOT NULL DEFAULT 'Requested',
    fare            DECIMAL(10,2)   NULL,          -- finalised on completion
    distance_km     DECIMAL(8,2)    NULL,
    duration_min    DECIMAL(8,2)    NULL,
    city            VARCHAR(100)    NOT NULL DEFAULT 'Rawalpindi',
    scheduled_at    DATETIME        NULL,          -- NULL for instant rides
    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_ride           PRIMARY KEY (ride_id),
    CONSTRAINT fk_ride_rider     FOREIGN KEY (rider_id)
                                     REFERENCES RIDER(rider_id)
                                     ON UPDATE CASCADE,
    CONSTRAINT fk_ride_driver    FOREIGN KEY (driver_id)
                                     REFERENCES DRIVER(driver_id)
                                     ON UPDATE CASCADE,
    CONSTRAINT fk_ride_vehicle   FOREIGN KEY (vehicle_id)
                                     REFERENCES VEHICLE(vehicle_id)
                                     ON UPDATE CASCADE,
    CONSTRAINT fk_ride_fare_rule FOREIGN KEY (fare_rule_id)
                                     REFERENCES FARE_RULE(fare_rule_id)
                                     ON UPDATE CASCADE,
    CONSTRAINT chk_ride_fare       CHECK (fare IS NULL OR fare >= 0.00),
    CONSTRAINT chk_ride_distance   CHECK (distance_km IS NULL
                                       OR distance_km > 0.00),
    CONSTRAINT chk_ride_duration   CHECK (duration_min IS NULL
                                       OR duration_min > 0.00)
);

-- Performance indexes on RIDE (common WHERE / JOIN columns)
CREATE INDEX idx_ride_rider   ON RIDE (rider_id);
CREATE INDEX idx_ride_driver  ON RIDE (driver_id);
CREATE INDEX idx_ride_status  ON RIDE (ride_status);


-- ============================================================
-- TABLE 8 : RIDE_HISTORY
--   Archive of completed or cancelled rides.
--   1 RIDE → at most 1 RIDE_HISTORY record (enforced by UNIQUE).
-- ============================================================
CREATE TABLE RIDE_HISTORY (
    history_id          INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    ride_id             INT UNSIGNED    NOT NULL,
    archived_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancellation_reason VARCHAR(500)    NULL,      -- NULL for completed rides

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_ride_history  PRIMARY KEY (history_id),
    CONSTRAINT fk_rh_ride       FOREIGN KEY (ride_id)
                                    REFERENCES RIDE(ride_id)
                                    ON DELETE CASCADE
                                    ON UPDATE CASCADE,
    CONSTRAINT uq_rh_ride       UNIQUE (ride_id)          -- 1:1 with RIDE
);


-- ============================================================
-- TABLE 9 : PROMO_CODE
--   Declared before PAYMENT so PAYMENT can reference it via FK.
-- ============================================================
CREATE TABLE PROMO_CODE (
    promo_id        INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    code            VARCHAR(30)     NOT NULL,
    discount_pct    DECIMAL(5,2)    NOT NULL,
    valid_until     DATE            NOT NULL,
    max_uses        INT UNSIGNED    NOT NULL DEFAULT 100,

    -- ── Keys & Constraints ──────────────────────────────────
    times_used      INT UNSIGNED    NOT NULL DEFAULT 0,

    CONSTRAINT pk_promo         PRIMARY KEY (promo_id),
    CONSTRAINT uq_promo_code    UNIQUE (code),
    CONSTRAINT chk_discount     CHECK (discount_pct BETWEEN 0.01 AND 100.00),
    CONSTRAINT chk_max_uses     CHECK (max_uses > 0)
);


-- ============================================================
-- TABLE 10 : PAYMENT
--   1 RIDE → exactly 1 PAYMENT (enforced by UNIQUE on ride_id).
--   promo_id is nullable (not every ride uses a promo code).
-- ============================================================
CREATE TABLE PAYMENT (
    payment_id      INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    ride_id         INT UNSIGNED    NOT NULL,
    rider_id        INT UNSIGNED    NOT NULL DEFAULT 0,
    promo_id        INT UNSIGNED    NULL,
    amount          DECIMAL(10,2)   NOT NULL,
    pay_method      ENUM('Cash','Wallet','Card')
                                    NOT NULL,
    pay_status      ENUM('Pending','Paid','Failed','Refunded')
                                    NOT NULL DEFAULT 'Pending',
    txn_date        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    promo_discount  DECIMAL(10,2)   NOT NULL DEFAULT 0.00,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_payment         PRIMARY KEY (payment_id),
    CONSTRAINT fk_payment_ride    FOREIGN KEY (ride_id)
                                      REFERENCES RIDE(ride_id)
                                      ON UPDATE CASCADE,
    CONSTRAINT fk_payment_promo   FOREIGN KEY (promo_id)
                                      REFERENCES PROMO_CODE(promo_id)
                                      ON DELETE SET NULL
                                      ON UPDATE CASCADE,
    CONSTRAINT uq_payment_ride    UNIQUE (ride_id),          -- 1 RIDE : 1 PAYMENT
    CONSTRAINT chk_pay_amount     CHECK (amount         >= 0.00),
    CONSTRAINT chk_promo_disc     CHECK (promo_discount >= 0.00)
);


-- ============================================================
-- TABLE 11 : RATING
--   Both rider and driver rate each other after every trip.
--   UNIQUE (ride_id, rated_by) ensures each side rates only once.
-- ============================================================
CREATE TABLE RATING (
    rating_id       INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    ride_id         INT UNSIGNED    NOT NULL,
    rated_by        ENUM('Rider','Driver')  NOT NULL,
    rated_user_id   INT UNSIGNED    NOT NULL,
    score           TINYINT UNSIGNED NOT NULL,
    comment         TEXT            NULL,
    rated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_rating          PRIMARY KEY (rating_id),
    CONSTRAINT fk_rating_ride     FOREIGN KEY (ride_id)
                                      REFERENCES RIDE(ride_id)
                                      ON UPDATE CASCADE,
    CONSTRAINT fk_rating_user     FOREIGN KEY (rated_user_id)
                                      REFERENCES USER(user_id)
                                      ON UPDATE CASCADE,
    CONSTRAINT uq_one_rating_side UNIQUE (ride_id, rated_by),
    CONSTRAINT chk_score          CHECK (score BETWEEN 1 AND 5)
);


-- ============================================================
-- TABLE 12 : DRIVER_EARNINGS
--   One record per completed ride for the driver.
--   net_earn is a STORED GENERATED column (derived attribute).
-- ============================================================
CREATE TABLE DRIVER_EARNINGS (
    earn_id         INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    driver_id       INT UNSIGNED    NOT NULL,
    ride_id         INT UNSIGNED    NULL,           -- linked to the ride
    gross_earn      DECIMAL(10,2)   NOT NULL,
    commission_pct  DECIMAL(5,2)    NOT NULL,
    -- net_earn = gross_earn − (gross_earn × commission_pct / 100)
    net_earn        DECIMAL(10,2)   GENERATED ALWAYS AS
                        (gross_earn - (gross_earn * commission_pct / 100))
                        STORED,
    payout_status   ENUM('Pending','Requested','Paid')
                                    NOT NULL DEFAULT 'Pending',
    period          VARCHAR(10)     NOT NULL,       -- ISO week, e.g. '2026-W17'

    -- ── Keys & Constraints ──────────────────────────────────
    CONSTRAINT pk_earnings        PRIMARY KEY (earn_id),
    CONSTRAINT fk_earn_driver     FOREIGN KEY (driver_id)
                                      REFERENCES DRIVER(driver_id)
                                      ON UPDATE CASCADE,
    CONSTRAINT fk_earn_ride       FOREIGN KEY (ride_id)
                                      REFERENCES RIDE(ride_id)
                                      ON DELETE SET NULL
                                      ON UPDATE CASCADE,
    CONSTRAINT uq_earn_ride       UNIQUE (ride_id),            -- 1 ride → 1 earnings record
    CONSTRAINT chk_gross_earn     CHECK (gross_earn    >= 0.00),
    CONSTRAINT chk_commission_pct CHECK (commission_pct BETWEEN 0.00 AND 100.00)
);


-- ============================================================
-- TRIGGERS
-- ============================================================

DELIMITER $$

-- ── T1 : Update DRIVER.avg_rating after each new RATING ──────
CREATE TRIGGER trg_update_driver_avg_rating
AFTER INSERT ON RATING
FOR EACH ROW
BEGIN
    DECLARE v_avg DECIMAL(3,2);

    -- Only re-compute when a Rider rated a Driver
    IF NEW.rated_by = 'Rider' THEN
        SELECT AVG(r.score)
          INTO v_avg
          FROM RATING r
         WHERE r.rated_user_id = NEW.rated_user_id
           AND r.rated_by      = 'Rider';

        UPDATE DRIVER
           SET avg_rating = v_avg
         WHERE driver_id = NEW.rated_user_id;

        -- Flag driver if avg drops below 3.5
        IF v_avg < 3.5 THEN
            UPDATE USER
               SET account_status = 'Suspended'
             WHERE user_id = NEW.rated_user_id
               AND account_status = 'Active';
        END IF;
    END IF;
END$$

-- ── T2 : Update RIDER.avg_rating after each new RATING ───────
CREATE TRIGGER trg_update_rider_avg_rating
AFTER INSERT ON RATING
FOR EACH ROW
BEGIN
    DECLARE v_avg DECIMAL(3,2);

    IF NEW.rated_by = 'Driver' THEN
        SELECT AVG(r.score)
          INTO v_avg
          FROM RATING r
         WHERE r.rated_user_id = NEW.rated_user_id
           AND r.rated_by      = 'Driver';

        UPDATE RIDER
           SET avg_rating = v_avg
         WHERE rider_id = NEW.rated_user_id;
    END IF;
END$$

-- ── T3 : Auto-archive ride into RIDE_HISTORY on completion ───
CREATE TRIGGER trg_archive_completed_ride
AFTER UPDATE ON RIDE
FOR EACH ROW
BEGIN
    IF NEW.ride_status IN ('Completed', 'Cancelled')
       AND OLD.ride_status NOT IN ('Completed', 'Cancelled') THEN

        INSERT INTO RIDE_HISTORY (ride_id, archived_at, cancellation_reason)
        VALUES (
            NEW.ride_id,
            NOW(),
            CASE WHEN NEW.ride_status = 'Cancelled'
                 THEN 'Ride cancelled by system or user'
                 ELSE NULL
            END
        );
    END IF;
END$$

-- ── T4 : Increment RIDER.total_rides on completion ───────────
CREATE TRIGGER trg_increment_rider_trips
AFTER UPDATE ON RIDE
FOR EACH ROW
BEGIN
    IF NEW.ride_status = 'Completed'
       AND OLD.ride_status <> 'Completed' THEN
        UPDATE RIDER
           SET total_rides = total_rides + 1
         WHERE rider_id = NEW.rider_id;
    END IF;
END$$

-- ── T5 : Increment DRIVER.total_trips on completion ──────────
CREATE TRIGGER trg_increment_driver_trips
AFTER UPDATE ON RIDE
FOR EACH ROW
BEGIN
    IF NEW.ride_status = 'Completed'
       AND OLD.ride_status <> 'Completed' THEN
        UPDATE DRIVER
           SET total_trips = total_trips + 1
         WHERE driver_id = NEW.driver_id;
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- VIEWS
-- ============================================================

-- ── V1 : Top-rated drivers (Leaderboard) ─────────────────────
CREATE VIEW vw_driver_leaderboard AS
SELECT
    d.driver_id,
    u.full_name,
    u.phone,
    d.avg_rating,
    d.total_trips,
    d.avail_status
FROM DRIVER d
JOIN USER   u ON u.user_id = d.driver_id
WHERE d.verify_status = 'Verified'
ORDER BY d.avg_rating DESC, d.total_trips DESC;

-- ── V2 : Platform revenue summary ────────────────────────────
CREATE VIEW vw_revenue_summary AS
SELECT
    DATE(p.txn_date)  AS txn_day,
    p.pay_method,
    COUNT(*)          AS total_transactions,
    SUM(p.amount)     AS gross_revenue,
    SUM(p.promo_discount) AS total_discounts,
    SUM(p.amount - p.promo_discount) AS net_revenue
FROM PAYMENT p
WHERE p.pay_status = 'Paid'
GROUP BY DATE(p.txn_date), p.pay_method;

-- ── V3 : Active ride requests (for driver-matching logic) ─────
CREATE VIEW vw_pending_rides AS
SELECT
    r.ride_id,
    r.pickup_loc,
    r.dropoff_loc,
    r.ride_status,
    r.created_at,
    r.scheduled_at,
    u.full_name   AS rider_name,
    u.phone       AS rider_phone
FROM RIDE r
JOIN RIDER ri ON ri.rider_id = r.rider_id
JOIN USER  u  ON u.user_id   = r.rider_id
WHERE r.ride_status = 'Requested';


-- ============================================================
-- STORED PROCEDURES
-- ============================================================

DELIMITER $$

-- ── SP1 : Calculate fare with surge pricing ───────────────────
CREATE PROCEDURE sp_calculate_fare (
    IN  p_ride_id       INT UNSIGNED,
    OUT p_final_fare    DECIMAL(10,2)
)
BEGIN
    DECLARE v_distance     DECIMAL(8,2);
    DECLARE v_duration     DECIMAL(8,2);
    DECLARE v_vtype        ENUM('Economy','Premium','Bike');
    DECLARE v_base         DECIMAL(8,2);
    DECLARE v_per_km       DECIMAL(8,2);
    DECLARE v_per_min      DECIMAL(8,2);
    DECLARE v_surge        DECIMAL(4,2);
    DECLARE v_raw_fare     DECIMAL(10,2);

    -- Fetch ride details
    SELECT ri.distance_km, ri.duration_min, v.vehicle_type
      INTO v_distance, v_duration, v_vtype
      FROM RIDE ri
      JOIN VEHICLE v ON v.vehicle_id = ri.vehicle_id
     WHERE ri.ride_id = p_ride_id;

    -- Fetch matching fare rule
    SELECT base_rate, per_km_rate, per_min_rate, surge_mult
      INTO v_base, v_per_km, v_per_min, v_surge
      FROM FARE_RULE
     WHERE vehicle_type = v_vtype
     LIMIT 1;

    -- Formula: (Base + KM×dist + Min×dur) × surge
    SET v_raw_fare    = (v_base
                         + (v_per_km  * v_distance)
                         + (v_per_min * v_duration)) * v_surge;

    SET p_final_fare  = ROUND(v_raw_fare, 2);

    -- Write result back to RIDE table
    UPDATE RIDE
       SET fare = p_final_fare
     WHERE ride_id = p_ride_id;
END$$

-- ── SP2 : Apply promo code to a payment ──────────────────────
CREATE PROCEDURE sp_apply_promo (
    IN  p_payment_id    INT UNSIGNED,
    IN  p_promo_code    VARCHAR(30),
    OUT p_message       VARCHAR(200)
)
BEGIN
    DECLARE v_promo_id      INT UNSIGNED;
    DECLARE v_discount_pct  DECIMAL(5,2);
    DECLARE v_valid_until   DATE;
    DECLARE v_max_uses      INT UNSIGNED;
    DECLARE v_current_uses  INT UNSIGNED;
    DECLARE v_amount        DECIMAL(10,2);
    DECLARE v_discount_amt  DECIMAL(10,2);

    -- Lookup promo
    SELECT promo_id, discount_pct, valid_until, max_uses
      INTO v_promo_id, v_discount_pct, v_valid_until, v_max_uses
      FROM PROMO_CODE
     WHERE code = p_promo_code
     LIMIT 1;

    IF v_promo_id IS NULL THEN
        SET p_message = 'ERROR: Promo code not found.';
    ELSEIF v_valid_until < CURDATE() THEN
        SET p_message = 'ERROR: Promo code has expired.';
    ELSE
        -- Count how many times this promo has been used
        SELECT COUNT(*) INTO v_current_uses
          FROM PAYMENT
         WHERE promo_id = v_promo_id;

        IF v_current_uses >= v_max_uses THEN
            SET p_message = 'ERROR: Promo code usage limit reached.';
        ELSE
            SELECT amount INTO v_amount
              FROM PAYMENT WHERE payment_id = p_payment_id;

            SET v_discount_amt = ROUND(v_amount * v_discount_pct / 100, 2);

            UPDATE PAYMENT
               SET promo_id       = v_promo_id,
                   promo_discount  = v_discount_amt,
                   amount          = GREATEST(0, v_amount - v_discount_amt)
             WHERE payment_id = p_payment_id;

            SET p_message = CONCAT('SUCCESS: Discount of PKR ',
                                   v_discount_amt, ' applied.');
        END IF;
    END IF;
END$$

DELIMITER ;


-- ============================================================
-- ROLE-BASED ACCESS CONTROL  (DCL)
-- ============================================================

-- Create MySQL users for each role
CREATE USER IF NOT EXISTS 'rf_admin'@'localhost'   IDENTIFIED BY 'AdminPass!2026';
CREATE USER IF NOT EXISTS 'rf_driver'@'localhost'  IDENTIFIED BY 'DriverPass!2026';
CREATE USER IF NOT EXISTS 'rf_rider'@'localhost'   IDENTIFIED BY 'RiderPass!2026';

-- ── Admin : full control ──────────────────────────────────────
GRANT ALL PRIVILEGES ON rideflow.* TO 'rf_admin'@'localhost';

-- ── Driver : own profile + rides + earnings (no USER table) ───
GRANT SELECT, UPDATE ON rideflow.DRIVER          TO 'rf_driver'@'localhost';
GRANT SELECT, UPDATE ON rideflow.VEHICLE         TO 'rf_driver'@'localhost';
GRANT SELECT, UPDATE ON rideflow.RIDE            TO 'rf_driver'@'localhost';
GRANT SELECT         ON rideflow.RIDE_HISTORY    TO 'rf_driver'@'localhost';
GRANT SELECT         ON rideflow.DRIVER_EARNINGS TO 'rf_driver'@'localhost';
GRANT INSERT         ON rideflow.RATING          TO 'rf_driver'@'localhost';
GRANT SELECT         ON rideflow.FARE_RULE       TO 'rf_driver'@'localhost';

-- ── Rider : own profile + rides + payments ─────────────────────
GRANT SELECT, UPDATE ON rideflow.RIDER           TO 'rf_rider'@'localhost';
GRANT INSERT, SELECT ON rideflow.RIDE            TO 'rf_rider'@'localhost';
GRANT SELECT         ON rideflow.RIDE_HISTORY    TO 'rf_rider'@'localhost';
GRANT SELECT, INSERT ON rideflow.PAYMENT         TO 'rf_rider'@'localhost';
GRANT INSERT         ON rideflow.RATING          TO 'rf_rider'@'localhost';
GRANT SELECT         ON rideflow.PROMO_CODE      TO 'rf_rider'@'localhost';

-- Revoke destructive ops from non-admins
REVOKE DELETE ON rideflow.RIDE     FROM 'rf_rider'@'localhost';
REVOKE DELETE ON rideflow.PAYMENT  FROM 'rf_rider'@'localhost';

FLUSH PRIVILEGES;


-- ============================================================
-- END OF SCRIPT
-- ============================================================

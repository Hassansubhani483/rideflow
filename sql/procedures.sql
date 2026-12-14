-- ============================================================
--  RideFlow — Stored Procedures + Triggers
--  Run this in MySQL Workbench connected to Aiven
--  Make sure rideflow is selected as active schema
-- ============================================================

USE rideflow;

-- ============================================================
-- VIEWS (safe to run without DELIMITER)
-- ============================================================

CREATE OR REPLACE VIEW ActiveRidesView AS
SELECT r.ride_id, r.city, r.pickup_loc, r.dropoff_loc, r.ride_status,
    r.fare, r.created_at,
    rider_u.full_name AS rider_name, rider_u.phone AS rider_phone,
    driver_u.full_name AS driver_name, driver_u.phone AS driver_phone,
    CONCAT(v.make,' ',v.model) AS vehicle, v.license_plate, v.vehicle_type
FROM RIDE r
JOIN USER rider_u  ON rider_u.user_id  = r.rider_id
JOIN USER driver_u ON driver_u.user_id = r.driver_id
JOIN VEHICLE v     ON v.vehicle_id     = r.vehicle_id
WHERE r.ride_status IN ('Accepted','DriverEnRoute','InProgress');

CREATE OR REPLACE VIEW TopDriversView AS
SELECT d.driver_id, u.full_name, u.phone, d.avg_rating, d.total_trips,
    d.avail_status, v.vehicle_type, CONCAT(v.make,' ',v.model) AS vehicle, v.license_plate
FROM DRIVER d
JOIN USER u    ON u.user_id   = d.driver_id
JOIN VEHICLE v ON v.driver_id = d.driver_id AND v.v_verify_status = 'Verified'
WHERE d.avg_rating > 4.5 AND d.verify_status = 'Verified'
ORDER BY d.avg_rating DESC;

CREATE OR REPLACE VIEW RevenueByCity AS
SELECT r.city,
    COUNT(p.payment_id) AS total_rides,
    SUM(p.amount) AS gross_revenue,
    SUM(p.promo_discount) AS total_discounts,
    SUM(p.amount - p.promo_discount) AS net_revenue,
    AVG(p.amount) AS avg_fare
FROM PAYMENT p
JOIN RIDE r ON r.ride_id = p.ride_id
WHERE p.pay_status = 'Paid'
GROUP BY r.city;

CREATE OR REPLACE VIEW DriverLeaderboardView AS
SELECT RANK() OVER (ORDER BY d.avg_rating DESC, d.total_trips DESC) AS `rank`,
    d.driver_id, u.full_name, u.phone, d.avg_rating, d.total_trips, d.avail_status
FROM DRIVER d
JOIN USER u ON u.user_id = d.driver_id
WHERE d.verify_status = 'Verified';

CREATE OR REPLACE VIEW PendingRidesView AS
SELECT r.ride_id, r.pickup_loc, r.dropoff_loc, r.city,
    r.scheduled_at, r.created_at, u.full_name AS rider_name, u.phone AS rider_phone
FROM RIDE r
JOIN USER u ON u.user_id = r.rider_id
WHERE r.ride_status = 'Requested';

-- ============================================================
-- STORED PROCEDURES
-- ============================================================

DELIMITER $$

DROP PROCEDURE IF EXISTS sp_calculate_fare$$
CREATE PROCEDURE sp_calculate_fare(
    IN  p_ride_id    INT UNSIGNED,
    OUT p_final_fare DECIMAL(10,2)
)
BEGIN
    DECLARE v_distance DECIMAL(8,2);
    DECLARE v_duration DECIMAL(8,2);
    DECLARE v_vtype    VARCHAR(20);
    DECLARE v_base     DECIMAL(8,2);
    DECLARE v_per_km   DECIMAL(8,2);
    DECLARE v_per_min  DECIMAL(8,2);
    DECLARE v_surge    DECIMAL(4,2);
    SELECT ri.distance_km, ri.duration_min, v.vehicle_type
      INTO v_distance, v_duration, v_vtype
      FROM RIDE ri JOIN VEHICLE v ON v.vehicle_id = ri.vehicle_id
     WHERE ri.ride_id = p_ride_id;
    SELECT base_rate, per_km_rate, per_min_rate, surge_mult
      INTO v_base, v_per_km, v_per_min, v_surge
      FROM FARE_RULE WHERE vehicle_type = v_vtype LIMIT 1;
    SET p_final_fare = ROUND(
        (v_base + (v_per_km * v_distance) + (v_per_min * v_duration)) * v_surge, 2);
    UPDATE RIDE SET fare = p_final_fare WHERE ride_id = p_ride_id;
END$$

DROP PROCEDURE IF EXISTS sp_apply_promo$$
CREATE PROCEDURE sp_apply_promo(
    IN  p_payment_id INT UNSIGNED,
    IN  p_promo_code VARCHAR(30),
    OUT p_message    VARCHAR(255)
)
BEGIN
    DECLARE v_promo_id    INT UNSIGNED DEFAULT NULL;
    DECLARE v_disc_pct    DECIMAL(5,2);
    DECLARE v_valid_until DATE;
    DECLARE v_max_uses    INT UNSIGNED;
    DECLARE v_times_used  INT UNSIGNED;
    DECLARE v_amount      DECIMAL(10,2);
    DECLARE v_disc_amount DECIMAL(10,2);
    SELECT promo_id, discount_pct, valid_until, max_uses, times_used
      INTO v_promo_id, v_disc_pct, v_valid_until, v_max_uses, v_times_used
      FROM PROMO_CODE WHERE code = p_promo_code LIMIT 1;
    IF v_promo_id IS NULL THEN
        SET p_message = 'ERROR: Promo code not found.';
    ELSEIF v_valid_until < CURDATE() THEN
        SET p_message = 'ERROR: Promo code expired.';
    ELSEIF v_times_used >= v_max_uses THEN
        SET p_message = 'ERROR: Promo code limit reached.';
    ELSE
        SELECT amount INTO v_amount FROM PAYMENT WHERE payment_id = p_payment_id;
        SET v_disc_amount = ROUND(v_amount * v_disc_pct / 100, 2);
        UPDATE PAYMENT
           SET promo_id = v_promo_id, promo_discount = v_disc_amount,
               amount = GREATEST(0, v_amount - v_disc_amount)
         WHERE payment_id = p_payment_id;
        SET p_message = CONCAT('SUCCESS: PKR ', v_disc_amount, ' discount applied.');
    END IF;
END$$

DROP PROCEDURE IF EXISTS sp_rider_history$$
CREATE PROCEDURE sp_rider_history(IN p_rider_id INT UNSIGNED)
BEGIN
    SELECT r.ride_id, r.pickup_loc, r.dropoff_loc, r.city, r.ride_status,
        r.fare, r.distance_km, r.duration_min, r.created_at,
        IFNULL(u.full_name, 'N/A') AS driver_name,
        IFNULL(CONCAT(v.make,' ',v.model),'') AS vehicle,
        IFNULL(p.pay_method,'—') AS pay_method,
        IFNULL(p.pay_status,'—') AS pay_status
    FROM RIDE r
    LEFT JOIN DRIVER  d ON d.driver_id  = r.driver_id
    LEFT JOIN USER    u ON u.user_id    = d.driver_id
    LEFT JOIN VEHICLE v ON v.vehicle_id = r.vehicle_id
    LEFT JOIN PAYMENT p ON p.ride_id    = r.ride_id
    WHERE r.rider_id = p_rider_id
    ORDER BY r.created_at DESC;
END$$

DROP PROCEDURE IF EXISTS sp_driver_summary$$
CREATE PROCEDURE sp_driver_summary(IN p_driver_id INT UNSIGNED)
BEGIN
    SELECT d.total_trips, d.avg_rating, d.avail_status, d.verify_status,
        COALESCE(SUM(de.net_earn), 0) AS lifetime_earnings,
        COALESCE(SUM(CASE WHEN de.payout_status='Pending' THEN de.net_earn ELSE 0 END), 0) AS pending_payout
    FROM DRIVER d
    LEFT JOIN DRIVER_EARNINGS de ON de.driver_id = d.driver_id
    WHERE d.driver_id = p_driver_id
    GROUP BY d.driver_id, d.total_trips, d.avg_rating, d.avail_status, d.verify_status;
END$$

DROP PROCEDURE IF EXISTS sp_admin_summary$$
CREATE PROCEDURE sp_admin_summary()
BEGIN
    SELECT
        (SELECT COUNT(*) FROM USER   WHERE account_status='Active')    AS active_users,
        (SELECT COUNT(*) FROM DRIVER WHERE verify_status='Verified')   AS verified_drivers,
        (SELECT COUNT(*) FROM RIDE   WHERE ride_status='Completed')    AS total_completed,
        (SELECT COUNT(*) FROM RIDE   WHERE ride_status='Requested')    AS pending_rides,
        (SELECT COALESCE(SUM(amount),0) FROM PAYMENT WHERE pay_status='Paid')      AS total_revenue,
        (SELECT COALESCE(SUM(amount),0) FROM PAYMENT WHERE pay_status='Refunded')  AS total_refunds;
END$$

-- ============================================================
-- TRIGGERS
-- ============================================================

DROP TRIGGER IF EXISTS trg_payment_paid_complete_ride$$
CREATE TRIGGER trg_payment_paid_complete_ride
AFTER UPDATE ON PAYMENT FOR EACH ROW
BEGIN
    IF NEW.pay_status = 'Paid' AND OLD.pay_status <> 'Paid' THEN
        UPDATE RIDE SET ride_status = 'Completed'
        WHERE ride_id = NEW.ride_id AND ride_status = 'InProgress';
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_flag_low_driver$$
CREATE TRIGGER trg_flag_low_driver
AFTER INSERT ON RATING FOR EACH ROW
BEGIN
    DECLARE v_avg DECIMAL(3,2);
    IF NEW.rated_by = 'Rider' THEN
        SELECT AVG(score) INTO v_avg FROM RATING
        WHERE rated_user_id = NEW.rated_user_id AND rated_by = 'Rider';
        UPDATE DRIVER SET avg_rating = v_avg WHERE driver_id = NEW.rated_user_id;
        IF v_avg < 3.5 THEN
            UPDATE USER SET account_status = 'Suspended'
            WHERE user_id = NEW.rated_user_id AND account_status = 'Active';
        END IF;
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_increment_promo_usage$$
CREATE TRIGGER trg_increment_promo_usage
AFTER UPDATE ON PAYMENT FOR EACH ROW
BEGIN
    IF NEW.promo_id IS NOT NULL AND OLD.promo_id IS NULL THEN
        UPDATE PROMO_CODE SET times_used = times_used + 1
        WHERE promo_id = NEW.promo_id;
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_update_rider_rating$$
CREATE TRIGGER trg_update_rider_rating
AFTER INSERT ON RATING FOR EACH ROW
BEGIN
    DECLARE v_avg DECIMAL(3,2);
    IF NEW.rated_by = 'Driver' THEN
        SELECT AVG(score) INTO v_avg FROM RATING
        WHERE rated_user_id = NEW.rated_user_id AND rated_by = 'Driver';
        UPDATE RIDER SET avg_rating = v_avg WHERE rider_id = NEW.rated_user_id;
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_auto_archive_ride$$
CREATE TRIGGER trg_auto_archive_ride
AFTER UPDATE ON RIDE FOR EACH ROW
BEGIN
    IF NEW.ride_status IN ('Completed','Cancelled')
       AND OLD.ride_status NOT IN ('Completed','Cancelled') THEN
        INSERT IGNORE INTO RIDE_HISTORY (ride_id, archived_at, cancellation_reason)
        VALUES (NEW.ride_id, NOW(),
            CASE WHEN NEW.ride_status = 'Cancelled' THEN 'Cancelled by rider or driver' ELSE NULL END);
        IF NEW.ride_status = 'Completed' THEN
            UPDATE RIDER SET total_rides = total_rides + 1 WHERE rider_id = NEW.rider_id;
            UPDATE DRIVER SET total_trips = total_trips + 1 WHERE driver_id = NEW.driver_id;
        END IF;
    END IF;
END$$

DELIMITER ;

-- ============================================================
-- VERIFY
-- ============================================================

SELECT routine_name, routine_type
FROM information_schema.routines
WHERE routine_schema = 'rideflow'
ORDER BY routine_type, routine_name;

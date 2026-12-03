-- RestoVision AI : schéma PostgreSQL (généré depuis app/models.py ; référence : migrations Alembic)

CREATE TABLE organizations (
	id SERIAL NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_organizations PRIMARY KEY (id)
);

CREATE TABLE restaurants (
	id SERIAL NOT NULL, 
	organization_id INTEGER, 
	name VARCHAR(120) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	language VARCHAR(2) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_restaurants PRIMARY KEY (id), 
	CONSTRAINT fk_restaurants_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id)
);
CREATE INDEX ix_restaurants_organization_id ON restaurants (organization_id);

CREATE TABLE categories (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	CONSTRAINT pk_categories PRIMARY KEY (id), 
	CONSTRAINT fk_categories_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE INDEX ix_categories_restaurant_id ON categories (restaurant_id);

CREATE TABLE customers (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	phone VARCHAR(30) NOT NULL, 
	consent BOOLEAN NOT NULL, 
	points INTEGER NOT NULL, 
	visits INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_customers PRIMARY KEY (id), 
	CONSTRAINT uq_customers_restaurant_id UNIQUE (restaurant_id, phone), 
	CONSTRAINT fk_customers_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE INDEX ix_customers_restaurant_id ON customers (restaurant_id);

CREATE TABLE dining_tables (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	number INTEGER NOT NULL, 
	capacity INTEGER NOT NULL, 
	zone VARCHAR(40) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	CONSTRAINT pk_dining_tables PRIMARY KEY (id), 
	CONSTRAINT uq_dining_tables_restaurant_id UNIQUE (restaurant_id, number), 
	CONSTRAINT fk_dining_tables_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE INDEX ix_dining_tables_restaurant_id ON dining_tables (restaurant_id);

CREATE TABLE ingredients (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	unit VARCHAR(20) NOT NULL, 
	stock FLOAT NOT NULL, 
	alert_threshold FLOAT NOT NULL, 
	unit_cost FLOAT NOT NULL, 
	CONSTRAINT pk_ingredients PRIMARY KEY (id), 
	CONSTRAINT fk_ingredients_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE INDEX ix_ingredients_restaurant_id ON ingredients (restaurant_id);

CREATE TABLE suppliers (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	contact VARCHAR(200) NOT NULL, 
	CONSTRAINT pk_suppliers PRIMARY KEY (id), 
	CONSTRAINT fk_suppliers_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE INDEX ix_suppliers_restaurant_id ON suppliers (restaurant_id);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(200) NOT NULL, 
	password_hash VARCHAR(300) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	CONSTRAINT pk_users PRIMARY KEY (id), 
	CONSTRAINT fk_users_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_restaurant_id ON users (restaurant_id);

CREATE TABLE vision_devices (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	key_hash VARCHAR(64) NOT NULL, 
	last_seen TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_vision_devices PRIMARY KEY (id), 
	CONSTRAINT fk_vision_devices_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT uq_vision_devices_key_hash UNIQUE (key_hash)
);
CREATE INDEX ix_vision_devices_restaurant_id ON vision_devices (restaurant_id);

CREATE TABLE dishes (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	category_id INTEGER, 
	name VARCHAR(120) NOT NULL, 
	price INTEGER NOT NULL, 
	available BOOLEAN NOT NULL, 
	CONSTRAINT pk_dishes PRIMARY KEY (id), 
	CONSTRAINT fk_dishes_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_dishes_category_id_categories FOREIGN KEY(category_id) REFERENCES categories (id)
);
CREATE INDEX ix_dishes_restaurant_id ON dishes (restaurant_id);

CREATE TABLE occupancy_readings (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	table_id INTEGER, 
	zone VARCHAR(40) NOT NULL, 
	people INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_occupancy_readings PRIMARY KEY (id), 
	CONSTRAINT fk_occupancy_readings_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_occupancy_readings_table_id_dining_tables FOREIGN KEY(table_id) REFERENCES dining_tables (id)
);
CREATE INDEX ix_occ_restaurant_created ON occupancy_readings (restaurant_id, created_at);
CREATE INDEX ix_occ_table_created ON occupancy_readings (table_id, created_at);

CREATE TABLE orders (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	table_id INTEGER NOT NULL, 
	waiter_id INTEGER, 
	status VARCHAR(20) NOT NULL, 
	customer_id INTEGER, 
	discount INTEGER DEFAULT '0' NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	ready_at TIMESTAMP WITHOUT TIME ZONE, 
	served_at TIMESTAMP WITHOUT TIME ZONE, 
	paid_at TIMESTAMP WITHOUT TIME ZONE, 
	CONSTRAINT pk_orders PRIMARY KEY (id), 
	CONSTRAINT fk_orders_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_orders_table_id_dining_tables FOREIGN KEY(table_id) REFERENCES dining_tables (id), 
	CONSTRAINT fk_orders_waiter_id_users FOREIGN KEY(waiter_id) REFERENCES users (id), 
	CONSTRAINT fk_orders_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE SET NULL
);
CREATE INDEX ix_orders_restaurant_created ON orders (restaurant_id, created_at);

CREATE TABLE purchases (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	supplier_id INTEGER, 
	ingredient_id INTEGER NOT NULL, 
	quantity FLOAT NOT NULL, 
	total_cost INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_purchases PRIMARY KEY (id), 
	CONSTRAINT fk_purchases_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_purchases_supplier_id_suppliers FOREIGN KEY(supplier_id) REFERENCES suppliers (id), 
	CONSTRAINT fk_purchases_ingredient_id_ingredients FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);
CREATE INDEX ix_purchases_restaurant_id ON purchases (restaurant_id);

CREATE TABLE reservations (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	table_id INTEGER, 
	customer_name VARCHAR(120) NOT NULL, 
	phone VARCHAR(30) NOT NULL, 
	party_size INTEGER NOT NULL, 
	starts_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	duration_min INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	notes VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_reservations PRIMARY KEY (id), 
	CONSTRAINT fk_reservations_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_reservations_table_id_dining_tables FOREIGN KEY(table_id) REFERENCES dining_tables (id)
);
CREATE INDEX ix_reservations_restaurant_start ON reservations (restaurant_id, starts_at);

CREATE TABLE stock_movements (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	ingredient_id INTEGER NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	quantity FLOAT NOT NULL, 
	reference VARCHAR(60) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_stock_movements PRIMARY KEY (id), 
	CONSTRAINT fk_stock_movements_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_stock_movements_ingredient_id_ingredients FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);
CREATE INDEX ix_stock_movements_ingredient_id ON stock_movements (ingredient_id);
CREATE INDEX ix_stock_movements_restaurant_id ON stock_movements (restaurant_id);

CREATE TABLE loyalty_transactions (
	id SERIAL NOT NULL, 
	restaurant_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	order_id INTEGER, 
	points INTEGER NOT NULL, 
	reason VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_loyalty_transactions PRIMARY KEY (id), 
	CONSTRAINT fk_loyalty_transactions_restaurant_id_restaurants FOREIGN KEY(restaurant_id) REFERENCES restaurants (id), 
	CONSTRAINT fk_loyalty_transactions_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE CASCADE, 
	CONSTRAINT fk_loyalty_transactions_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id)
);
CREATE INDEX ix_loyalty_transactions_customer_id ON loyalty_transactions (customer_id);
CREATE INDEX ix_loyalty_transactions_restaurant_id ON loyalty_transactions (restaurant_id);

CREATE TABLE order_items (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	dish_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price INTEGER NOT NULL, 
	note VARCHAR(200) NOT NULL, 
	CONSTRAINT pk_order_items PRIMARY KEY (id), 
	CONSTRAINT fk_order_items_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT fk_order_items_dish_id_dishes FOREIGN KEY(dish_id) REFERENCES dishes (id)
);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	amount INTEGER NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	paid_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	CONSTRAINT pk_payments PRIMARY KEY (id), 
	CONSTRAINT uq_payments_order_id UNIQUE (order_id), 
	CONSTRAINT fk_payments_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id)
);

CREATE TABLE recipe_lines (
	dish_id INTEGER NOT NULL, 
	ingredient_id INTEGER NOT NULL, 
	quantity FLOAT NOT NULL, 
	CONSTRAINT pk_recipe_lines PRIMARY KEY (dish_id, ingredient_id), 
	CONSTRAINT fk_recipe_lines_dish_id_dishes FOREIGN KEY(dish_id) REFERENCES dishes (id) ON DELETE CASCADE, 
	CONSTRAINT fk_recipe_lines_ingredient_id_ingredients FOREIGN KEY(ingredient_id) REFERENCES ingredients (id)
);

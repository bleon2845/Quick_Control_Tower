-- Drayage port and ramp locations from data/ZipCode_Ports.xlsx.
-- Target database: usa_operation. Safe to re-run.

CREATE TABLE IF NOT EXISTS public_quote_ports (
    id          BIGSERIAL PRIMARY KEY,
    country     TEXT NOT NULL,
    state_code  TEXT NOT NULL,
    city        TEXT NOT NULL,
    port_name   TEXT NOT NULL,
    address     TEXT NOT NULL,
    zip_code    TEXT NOT NULL,
    CONSTRAINT public_quote_ports_lane_key UNIQUE (country, state_code, city, port_name, address, zip_code)
);

CREATE INDEX IF NOT EXISTS idx_public_quote_ports_zip
    ON public_quote_ports (zip_code);

INSERT INTO public_quote_ports (country, state_code, city, port_name, address, zip_code)
VALUES
('UNITED STATES', 'AK', 'Anchorage', 'Port of Anchorage', '2000 Anchorage Port Road', '99501'),
('UNITED STATES', 'AK', 'Whittier', 'Port of Whittier', '2000 Anchorage Port Road', '99693'),
('UNITED STATES', 'AL', 'North Bessemer', 'CSX - Birmingham Bessemer (CAICTF)', '2401 5th Ave.', '35020'),
('UNITED STATES', 'AL', 'McCalla', 'NS - Birmingham McCalla', '7100 Crescent Way', '35111'),
('UNITED STATES', 'AL', 'Huntsville', 'NS - Huntsville', '2850 Wall-Triana Highway', '35824'),
('UNITED STATES', 'AL', 'Mobile', 'APM - Port Mobile', '901 Ezra Trice Blvd', '36603'),
('UNITED STATES', 'AZ', 'Glendale', 'BNSF - Phoenix', '5281 Tom Murray Road', '85301'),
('UNITED STATES', 'AZ', 'Tucson', 'Port of Tucson', '6964 E. Century Park Drive', '85706'),
('UNITED STATES', 'AZ', 'Laveen Village', 'UP - Phoenix', '7211 West Southern Avenue', '85339'),
('UNITED STATES', 'AZ', 'Tucson', 'UP - Tucson', '6800 E. Century Park Drive', '85706'),
('UNITED STATES', 'CA', 'Long Beach', 'Long Beach Container Terminal - LBCT', '1171 Pier F Avenue', '90802'),
('UNITED STATES', 'CA', 'Long Beach', 'Pacific Container Terminal - PCT', '1512 Pier J Avenue', '90802'),
('UNITED STATES', 'CA', 'Los Angeles', 'APM Terminals - San Pedro', '2500 Navy Way', '90731'),
('UNITED STATES', 'CA', 'Port Hueneme', 'Port of Hueneme', '333 Ponoma Street', '93044'),
('UNITED STATES', 'CA', 'Long Beach', 'SSA Long Beach Pier A', '700 Pier A Plaza', '90813'),
('UNITED STATES', 'CA', 'Wilmington', 'TraPac', '920 West Harry Bridges Blvd', '90744'),
('UNITED STATES', 'CA', 'San Pedro', 'West Basin Container Terminal - WBCT', '2050 John S. Gibson Blvd.', '90731'),
('UNITED STATES', 'CA', 'Terminal Island', 'Yusen Terminals - YTI', '701 New Dock St.', '90731'),
('UNITED STATES', 'CA', 'Oakland', 'OICT - Oakland International Container Terminal', '1717 Middle Harbor Road', '94608'),
('UNITED STATES', 'CA', 'Stockton', 'Port of Stockton', '2201 West Washington Street', '95201'),
('UNITED STATES', 'CO', 'Denver', 'BNSF - Denver (Irondale)', '585 West 53rd Place', '80216'),
('UNITED STATES', 'CA', 'Hudson', 'BNSF - Hudson CO (Logistics Center)', '2001 Lch Ave', '80642'),
('UNITED STATES', 'CO', 'Denver', 'UP Denver - 40th Avenue', '4085 York St', '80216'),
('UNITED STATES', 'DE', 'Wilmington', 'Port of Wilmington, DE', 'One Hausel Road', '19801'),
('UNITED STATES', 'FL', 'Jacksonville', 'Jacksonville Port Blount Island - SSA Marine', '5800 William Mills St.', '32226'),
('UNITED STATES', 'FL', 'Jacksonville', 'CSX Jacksonville - Sportsman Club Road', '5902 Sportsman Club Road', '32219'),
('UNITED STATES', 'FL', 'Jacksonville', 'FEC - Jacksonville', '7150 Phillips Hwy', '32216'),
('UNITED STATES', 'FL', 'Jacksonville', 'NS Jacksonville - Edgewood Drive', '6098 Soutel Drive', '32219'),
('UNITED STATES', 'FL', 'Port Everglades', 'Florida International Terminal', '3800 McIntosh Rd.', '33316'),
('UNITED STATES', 'FL', 'Miami', 'APM - SFCT', '2299 Port Boulevard', '33132'),
('UNITED STATES', 'FL', 'Miami', 'POMTOC - South Florida Container Terminal (SFCT)', '2299 Port Boulevard', '33132'),
('UNITED STATES', 'FL', 'Fort Lauderdale', 'Port Everglades', '1850 Eller Drive', '33316'),
('UNITED STATES', 'FL', 'Panama City', 'Port Panama City', '1801 B Ave, , FL', '32401'),
('UNITED STATES', 'FL', 'Palmetto', 'Port Manatee', '300 Tampa Bay Way', '34221'),
('UNITED STATES', 'FL', 'Tampa', 'Port Tampa Bay', '2802 Guy N Verger Blvd', '33605'),
('UNITED STATES', 'FL', 'Tampa', 'CSX - 62nd Street', '1901 North 62nd Street', '33619'),
('UNITED STATES', 'FL', 'Titusville', 'FEC - Titusville', '6601 Tico Road', '32780'),
('UNITED STATES', 'FL', 'Winter Haven', 'CSX - Winter Haven', '3935 Intermodal Drive', '33884'),
('UNITED STATES', 'GA', 'Fairburn', 'BNSF - Atlanta', '6700 McLarin Road', '30213'),
('UNITED STATES', 'GA', 'Fairburn', 'CSX - Fairburn', '6954 McLarin Road', '30213'),
('UNITED STATES', 'GA', 'Atlanta', 'FEC - Atlanta', '1600 Marietta Road, NW - Gate 6', '30318'),
('UNITED STATES', 'GA', 'Austell', 'NS - Austell', '6000 Dr. Luke Glenn Garrett, Jr. Memorial Highway', '30106'),
('UNITED STATES', 'GA', 'Atlanta', 'NS - Inman Atlanta', '1600 Marietta Road', '30318'),
('UNITED STATES', 'GA', 'Garden City', 'Garden City Terminal - Savannah GA Port', '1 Main Gate Complex', '31408'),
('UNITED STATES', 'HI', 'Honolulu', 'Honolulu Matson Terminal', '1411 Sand Island Parkway', '96819'),
('UNITED STATES', 'IL', 'Elwood', 'BNSF Chicago - Logistics Park', '26664 Elwood International Port Rd', '60421'),
('UNITED STATES', 'IL', 'Harvey', 'CN Chicago- Harvey', '16800 South Center St.', '60426'),
('UNITED STATES', 'IL', 'Joliet', 'CN Chicago - Joliet', '785 Draper Ave', '60432'),
('UNITED STATES', 'IL', 'Chicago', 'CSX Chicago - 59th Street', '2101 W. 59th St.', '60636'),
('UNITED STATES', 'IL', 'Bedford Park', 'CSX Chicago - Bedford Park', '7000 W. 71st St.', '60638'),
('UNITED STATES', 'IL', 'Chicago', 'NS Chicago - 63rd St./Englewood', '6300 S. Indiana Ave.', '60637'),
('UNITED STATES', 'IL', 'Joliet', 'UP Chicago - Global IV (JIT) - G4', '3000 Centerpoint Way', '60436'),
('UNITED STATES', 'IN', 'Indianapolis', 'CN - Indianapolis (Senate Avenue Terminal)', '1585 S. Senate Ave.,', '46225'),
('UNITED STATES', 'IN', 'Indianapolis', 'CSX - Indianapolis ICTF', '1500 South Senate Avenue', '46225'),
('UNITED STATES', 'IN', 'Avon', 'CSX - Plainfield', '501 S. County Road 800E', '46123'),
('UNITED STATES', 'KY', 'Louisville', 'CSX - Lousiville', '8021 National Turnpike Rd', '40214'),
('UNITED STATES', 'KY', 'Louisville', 'NS Louisville - Appliance Park', '4913 Heller Street', '40218'),
('UNITED STATES', 'LA', 'New Orleans', 'New Orleans Terminal (NOT)', '50 Napoleon Ave', '70115'),
('UNITED STATES', 'MA', 'South Boston', 'Boston Conley Container Terminal', 'First & Farragut Road', '02127'),
('UNITED STATES', 'MA', 'West Springfield', 'CSX - West Springfield', '151 Day Street West', '01089'),
('UNITED STATES', 'MA', 'Worcester', 'CSX Worcester - Intransit Container', '53 Wiser Avenue', '01607'),
('UNITED STATES', 'MD', 'Baltimore', 'Baltimore Seagirt Marine Terminal', '2600 Broening Highway', '21224'),
('UNITED STATES', 'ME', 'Portland', 'Portland International Marine Terminal', '460 Commercial Street', '04101'),
('UNITED STATES', 'MI', 'Ferndale', 'CN Detroit - Moterm', '600 Fern Street', '48220'),
('UNITED STATES', 'MI', 'Detroit', 'CSX Detroit - Dix Avenue', '6570 Dix Avenue', '48209'),
('UNITED STATES', 'MI', 'Detroit', 'NS Detroit - Livernois Avenue', '2725 Livernois Avenue', '48209'),
('UNITED STATES', 'MN', 'St. Paul', 'BNSF Minneapolis - St. Paul (Midway)', '1701 Pierce Butler Route', '55104'),
('UNITED STATES', 'WI', 'New Richmond', 'CN Minneapolis - New Richmond', '1099 Business Hwy 64', '54017'),
('UNITED STATES', 'MN', 'Minneapolis', 'CPR - Minneapolis', '2800 Central Ave NE', '55418'),
('UNITED STATES', 'MN', 'Minneapolis', 'UP Minneapolis - Twin Cities', '525 Kasota Avenue SE', '55414'),
('UNITED STATES', 'KS', 'Edgerton', 'BNSF Kansas City - Logistics Park-KC', '34500 W 199th St', '66021'),
('UNITED STATES', 'MO', 'Kansas City', 'CPKC - Kansas City (fmrly KCS)', '3301 E 147th Street', '64147'),
('UNITED STATES', 'MO', 'Kansas City', 'CSX - Kansas City', '3301 East 147th Street', '64147'),
('UNITED STATES', 'MO', 'Kansas City', 'NS Kansas City - Voltz Yard', '4800 N. Kimball Drive', '64161'),
('UNITED STATES', 'MO', 'Kansas City', 'UP Kansas City - Neff Yard', '4801 Gardner Avenue', '64120'),
('UNITED STATES', 'MO', 'St. Louis', 'BNSF - St. Louis (Lindenwood)', '3500 Wellington Avenue', '63139'),
('UNITED STATES', 'IL', 'East St. Louis', 'CSX St. Louis - Rose Lake Yard', '3900 Rose Lake Road', '62201'),
('UNITED STATES', 'MO', 'St. Louis', 'NS St. Louis - Luther Yard', '7021 Hall Street', '63147'),
('UNITED STATES', 'IL', 'Dupo', 'UP St. Louis - Dupo', 'Highway 3 & State Street', '62239'),
('UNITED STATES', 'MS', 'Gulfport', 'Port of Gulfport', '30th Avenue South ExtensionWest Pier', '39501'),
('UNITED STATES', 'MS', 'Jackson', 'CN - Jackson', '360 Industrial Park Road', '39218'),
('UNITED STATES', 'MS', 'Richland', 'CPKC - Jackson (fmrly KCS)', '360 Industrial Park Road', '39218'),
('UNITED STATES', 'NC', 'Charlotte', 'Charlotte Inland Port', '1301 Exchange Street', '28208'),
('UNITED STATES', 'NC', 'Charlotte', 'CSX Charlotte - Hovis Road', '5430 Hovis Road', '28208'),
('UNITED STATES', 'NC', 'Charlotte', 'NS - Charlotte', '5710 West Boulevard', '28208'),
('UNITED STATES', 'NC', 'Greensboro', 'NS Greensboro - Merritt Drive', '1105 Merritt Drive', '27407'),
('UNITED STATES', 'NC', 'Battleboro', 'CSX Rocky Mount - Carolina Connector CCX', '5770 Old Battleboro Road', '27809'),
('UNITED STATES', 'NC', 'Wilmington', 'Port of Wilmington, NC', '1 Shipyard Blvd', '28412'),
('UNITED STATES', 'NE', 'Omaha', 'BNSF - Omaha', '4370 Gibson Road', '68107'),
('UNITED STATES', 'IA', 'Council Bluffs', 'UP - Council Bluffs', '2722 South Avenue', '51503'),
('UNITED STATES', 'NM', 'Albuquerque', 'BNSF - Albuquerque', '100 Woodward Street S.E.', '87102'),
('UNITED STATES', 'NV', 'Las Vegas', 'UP - Las Vegas', '4740 East Tropical Pkwy', '89030'),
('UNITED STATES', 'NV', 'Sparks', 'UP Reno - Sparks', '1151 Nugget Avenue', '89431'),
('UNITED STATES', 'NY', 'Mechanicville', 'NS - Albany (Mechanicville ramp)', '50 Route 67', '12118'),
('UNITED STATES', 'NY', 'Blasdell', 'CSX - Buffalo ICTF', '257 Lake Ave', '14219'),
('UNITED STATES', 'NY', 'Buffalo', 'NS - Buffalo Bison Yard', '500 Bison Parkway', '14227'),
('UNITED STATES', 'NJ', 'Elizabeth', 'APM New York - Port Elizabeth', '5080 McLester Street', '07207'),
('UNITED STATES', 'NJ', 'Elizabeth', 'New York Maher Container Terminal', '1210 Corbin Street', '07201'),
('UNITED STATES', 'NJ', 'Newark', 'PNCT-Pt Newark Container Term', '241 Calcutta Street', '07114'),
('UNITED STATES', 'NJ', 'Jersey City', 'New York Port Bayonne', '302 Port Jersey Blvd.', '07305'),
('UNITED STATES', 'NY', 'Staten Island', 'Port New York GCT - Staten Island (Howland Hook)', '300 Western Avenue', '10303'),
('UNITED STATES', 'NY', 'Brooklyn', 'Red Hook Terminal', '70 Hamilton Ave # 8', '11231'),
('UNITED STATES', 'NY', 'East Syracuse', 'CSX - East Syracuse', 'Freemont & Central Service Road', '13057'),
('UNITED STATES', 'OH', 'Cincinnati', 'CSX - Cincinnati Queensgate', '2149 Western Avenue', '45214'),
('UNITED STATES', 'OH', 'Cincinnati', 'NS - Cincinnati', '1400 Gest Street', '45203'),
('UNITED STATES', 'OH', 'Cleveland', 'CSX Cleveland - Collinwood', '601 East 152nd Street', '44110'),
('UNITED STATES', 'OH', 'Maple Heights', 'NS Cleveland - Maple Heights', '5300 Greenhurst Drive', '44137'),
('UNITED STATES', 'OH', 'Columbus', 'CSX - Columbus', '2351 West Belt Drive', '43228'),
('UNITED STATES', 'OH', 'Columbus', 'NS - Columbus Rickenbacker', '3329 Thoroughbred Drive', '43217'),
('UNITED STATES', 'OR', 'Portland', 'Port of Portland - T6 (Terminal 6)', '7201 N. Marine Dr', '97203'),
('UNITED STATES', 'PA', 'Philadelphia', 'Port of Philadelphia (Packer Ave)', 'Packer Ave & S Columbus Blvd.', '19148'),
('UNITED STATES', 'PA', 'Wall', 'NS - Pitsburg Pitcairn', '701 Wall Road', '15148'),
('UNITED STATES', 'SC', 'North Charleston', 'Hugh K. Leatherman Terminal - Charleston - HLT', '1500 Port Access Rd.', '29405'),
('UNITED STATES', 'SC', 'North Charleston', 'North Charleston Terminal - NCT RSA', '1000 Remount Road', '29406'),
('UNITED STATES', 'SC', 'Mt. Pleasant', 'Wando Welch Terminal - Charleston WWT', '400 Long Point Rd.', '29464'),
('UNITED STATES', 'SC', 'Greer', 'Greer - South Carolina Inland Port (SCIP)', '100 International Commerce Blvd.', '29651'),
('UNITED STATES', 'TN', 'Memphis', 'BNSF - Memphis (Shelby)', '4814 Lamar Ave.', '38118'),
('UNITED STATES', 'TN', 'Memphis', 'CN - Intermodal Gateway Memphis', '3588 Paul R. Lowry Road', '38109'),
('UNITED STATES', 'TN', 'Memphis', 'CSX - Memphis', '3588 Paul R. Lowry Road', '38109'),
('UNITED STATES', 'TN', 'Rossville', 'NS - Memphis Rossville', '3000 Norfolk Southern Way', '38066'),
('UNITED STATES', 'AR', 'Marion', 'UP - Memphis Marion', '5500 Kuhn Road', '72364'),
('UNITED STATES', 'TN', 'Nashville', 'CSX Nashville - Sidco Drive', '3086 Sidco Drive', '37204'),
('UNITED STATES', 'TX', 'Haslet', 'BNSF - Dallas Alliance', '1111 Intermodal Parkway', '76052'),
('UNITED STATES', 'TX', 'Wylie', 'CPKC - Dallas Wylie (WIT) (fmrly KCS)', '2800 N. State Hwy 78', '75098'),
('UNITED STATES', 'TX', 'Hutchins', 'UP - Dallas Intermodal Terminal (DIT)', '1550 Fulghum Rd', '75141'),
('UNITED STATES', 'TX', 'El Paso', 'BNSF - El Paso', '805 S. Sante Fe St.', '79901'),
('UNITED STATES', 'NM', 'Santa Teresa', 'UP - Santa Teresa', '9050 Strauss Road', '88008'),
('UNITED STATES', 'TX', 'Freeport', 'Port of Freeport, TX', '1001 Navigation Blvd.', '77541'),
('UNITED STATES', 'TX', 'La Porte', 'Port of Houston - Barbours Cut', '1515 E. Barbours Cut Boulevard', '77571'),
('UNITED STATES', 'TX', 'Seabrook', 'Port of Houston - Bayport Container Terminal', '12855 Port Road', '77586'),
('UNITED STATES', 'TX', 'Houston', 'Port of Houston - Jacinto Port International', '16398 Jacintoport Boulevard', '77015'),
('UNITED STATES', 'TX', 'Laredo', 'CPKC - Laredo (fmrly KCS)', '604 Serrano Road', '78046'),
('UNITED STATES', 'TX', 'Laredo', 'UP - Port Laredo', 'Interstate Hwy 35 North Mile Marker 12', '78041'),
('UNITED STATES', 'TX', 'Von Ormy', 'UP - San Antonio Intermodal Terminal (SAIT)', '13001 IH-35 South', '78073'),
('UNITED STATES', 'UT', 'Salt Lake City', 'UP - Salt Lake City', '1045 South 5500 West', '84104'),
('UNITED STATES', 'VA', 'Norfolk', 'Norfolk International Terminals (NIT)', '7737 Hampton Blvd.', '23505'),
('UNITED STATES', 'VA', 'Portsmouth', 'Portsmouth Marine Terminal - PMT', '2000 Seaboard Ave', '23707'),
('UNITED STATES', 'VA', 'Norfolk', 'Virginia International Terminals - VIT', 'P.O. Box 1387', '23501'),
('UNITED STATES', 'VA', 'Richmond', 'Port of Richmond', '5000 Deepwater Terminal Road', '23234'),
('UNITED STATES', 'WA', 'Tacoma', 'Husky Terminal & Stevedoring', '1101 Port of Tacoma Road - Terminal Four', '98421'),
('UNITED STATES', 'WA', 'Seattle', 'Port of Seattle', '2711 Alaskan Way', '98121'),
('UNITED STATES', 'WA', 'Tacoma', 'Port of Tacoma', '1 Sitcum Way', '98447'),
('UNITED STATES', 'WA', 'Seattle', 'Terminal 5 - SSA Seattle', '3443 W Marginal Way SW', '98106'),
('UNITED STATES', 'WA', 'Seattle', 'Terminal Y4 - Alaska Marine Lines', '6110 W. Marginal Way SW', '98106'),
('CANADA', 'AB', 'Calgary', 'CN - Calgary', '5310-27th Street, SE', 'T2C 1M7'),
('CANADA', 'AB', 'Edmonton', 'CN - Edmonton', '#4 12311 - 184th Street', 'T5V 1T3'),
('CANADA', 'AB', 'Edmonton', 'CPR - Edmonton', '10155 - 39th Ave', 'T6E 6C8'),
('CANADA', 'BC', 'Prince Rupert', 'Prince Rupert (Fairview Container Terminal)', '3100 Scott Road', 'V8J 3P4'),
('CANADA', 'BC', 'Vancouver', 'CN - Vancouver', '17569 - 104th Avenue', 'V4N 3M4'),
('CANADA', 'BC', 'Pitt Meadows', 'CPR - Pitt Meadows', '17900 Kennedy Road', 'V3Y 1Z'),
('CANADA', 'MB', 'Winnipeg', 'CN - Winnipeg (Symington Yard)', '560 Plessis Road', 'R2C 2Z4'),
('CANADA', 'MB', 'Winnipeg', 'CPR - Winnipeg', '611 Keewatin Street', 'R2X 2S2'),
('CANADA', 'NB', 'Saint John', 'Port Saint John', '10 King Street West', 'E2M 7Y5'),
('CANADA', 'NB', 'Moncton', 'CN - Gordon Yard', 'Delong Drive', 'E1C 1H7'),
('CANADA', 'NB', 'Saint John', 'CPR - Saint John', '10 King St. W', 'E2M 7Y5'),
('CANADA', 'NS', 'Halifax', 'PSA Halifax / Halterm Container Terminal', '577 Marginal Road', 'B3H 4P6'),
('CANADA', 'NS', 'Halifax', 'CN - Halifax', '3833 Barrington Street', 'B3K 5Z5'),
('CANADA', 'ON', 'Dryden', 'CPR - Dryden', 'P.O. Box 656', 'P8N 2Z3'),
('CANADA', 'ON', 'Thunder Bay', 'CPR - Thunder Bay', '210 – 110 Avenue', 'P7B 6S9'),
('CANADA', 'ON', 'Brampton', 'CN - Toronto Brampton Intermodal Terminal (BIT)', '76 Intermodal Drive', 'L6T 5K1'),
('CANADA', 'ON', 'Mississauga', 'CN - Toronto Malport', '7675 Torbram Road', 'L4T 3L8'),
('CANADA', 'ON', 'Vaughan', 'CPR - Toronto Vaughan', '9439 King''s Highway 50', 'LOJ 1CO'),
('CANADA', 'ON', 'Hamilton', 'Hamilton Container Terminal - Toronto HCT', '445 Sherman Ave North', 'L8L 8J6'),
('CANADA', 'QC', 'Montreal', 'Port of Montreal - Cast Terminal', '305 Curatteau St', 'H1L 6R6'),
('CANADA', 'QC', 'Montreal', 'Port of Montreal - Racine Terminal', 'Shed 57-64', 'H2X 2T6'),
('CANADA', 'QC', 'St. Laurent', 'CN - Montreal', '4500 Hickmore Street', 'H4T 1K2'),
('CANADA', 'SK', 'Regina', 'CN - Regina', '3701 East Bypass Service Road', 'H4T 1K2'),
('CANADA', 'SK', 'Saskatoon', 'CN - Chappell Yard', '1701 Chappell Drive', 'S7M 5J5')
ON CONFLICT (country, state_code, city, port_name, address, zip_code) DO NOTHING;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS origin_country TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS origin_location_name TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS origin_address TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS destination_country TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS destination_location_name TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS destination_address TEXT;

ALTER TABLE public_freight_quotes
    ALTER COLUMN commodity DROP NOT NULL;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_equipment_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_equipment_chk
    CHECK (
        equipment_type IN (
            'Dry Van 53''', 'Reefer', 'Flatbed', 'Step Deck', 'Lowboy', 'RGN',
            'Sprinter Van', 'Box Truck', 'Conestoga',
            'Container 20''', 'Container 40''', 'HC', 'Flat Rack', 'OGG',
            'Trailer', 'Truck 26', 'Van'
        )
    );

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_commodity_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_commodity_chk
    CHECK (
        (
            service_type <> 'Drayage'
            AND service_type <> 'Local'
            AND commodity IN ('General Cargo', 'Hazmat', 'Hazmat Reefer', 'Reefer', 'Product')
        )
        OR (
            service_type = 'Local'
            AND commodity IN ('General Cargo', 'Bonded', 'Hazmat', 'Hazmat Reefer', 'Reefer', 'Product')
        )
        OR (
            service_type = 'Drayage'
            AND (
                commodity IS NULL
                OR commodity ~ '^(General Cargo|Bonded|Hazmat|Reefer|Overweight|Residential|Pre-pull|Tri-axle)(, (General Cargo|Bonded|Hazmat|Reefer|Overweight|Residential|Pre-pull|Tri-axle))*$'
            )
        )
    );

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_drayage_location_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_drayage_location_chk
    CHECK (
        service_type <> 'Drayage'
        OR (
            origin_country IS NOT NULL
            AND origin_location_name IS NOT NULL
            AND origin_address IS NOT NULL
            AND destination_country IS NOT NULL
            AND destination_location_name IS NOT NULL
            AND destination_address IS NOT NULL
        )
        OR (
            origin_country IS NOT NULL
            AND origin_location_name IS NOT NULL
            AND origin_address IS NOT NULL
            AND destination_country IS NOT NULL
            AND destination_address IS NOT NULL
            AND destination_location_name IS NULL
        )
        OR (
            destination_country IS NOT NULL
            AND destination_location_name IS NOT NULL
            AND destination_address IS NOT NULL
            AND origin_country IS NOT NULL
            AND origin_address IS NOT NULL
            AND origin_location_name IS NULL
        )
    );

#include "ads1299.h"

#include <string.h>
#include "driver/spi_master.h"
#include "driver/gpio.h"
#include "esp_rom_sys.h"
#include "esp_check.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"

static const char* TAG = "ADS1299";

#define ADS1299_SPI_HOST SPI2_HOST
#define ADS1299_SPI_FREQ_HZ 1000000

#define ADS1299_CMD_WAKEUP  0x02
#define ADS1299_CMD_STANDBY 0x04
#define ADS1299_CMD_RESET   0x06
#define ADS1299_CMD_START   0x08
#define ADS1299_CMD_STOP    0x0A
#define ADS1299_CMD_RDATAC  0x10
#define ADS1299_CMD_SDATAC  0x11
#define ADS1299_CMD_RDATA   0x12
#define ADS1299_CMD_RREG    0x20
#define ADS1299_CMD_WREG    0x40

#define ADS1299_REG_ID          0x00
#define	ADS1299_REG_CONFIG1	0x01
#define ADS1299_REG_CONFIG2	0x02
#define ADS1299_REG_CONFIG3	0x03
#define ADS1299_REG_LOFF	0x04
#define ADS1299_REG_CH1SET	0x05
#define ADS1299_REG_BIAS_SENSP	0x0D
#define ADS1299_REG_BIAS_SENSN	0x0E
#define ADS1299_REG_LOFF_SENSP	0x0F
#define ADS1299_REG_LOFF_SENSN	0x10
#define ADS1299_REG_LOFF_FLIP	0x11
#define ADS1299_REG_MISC1	0x15
#define ADS1299_REG_CONFIG4	0x17

#define ADS1299_FRAME_SIZE 27

static gpio_num_t ads1299_drdy_pin = GPIO_NUM_NC;
static void (*ads1299_drdy_callback)(void) = NULL;

static gpio_num_t ads1299_start_pin = GPIO_NUM_NC;

static spi_device_handle_t ads_spi = NULL;

static SemaphoreHandle_t ads1299_spi_mutex = NULL;

static void ads1299_spi_lock(void) {
  if (ads1299_spi_mutex != NULL) {
    xSemaphoreTake(ads1299_spi_mutex, portMAX_DELAY);
  }
}

static void ads1299_spi_unlock(void) {
  if (ads1299_spi_mutex != NULL) {
    xSemaphoreGive(ads1299_spi_mutex);
  }
}

static void ads1299_spi_txrx(const uint8_t *tx, uint8_t *rx, size_t len) {
  spi_transaction_t t = {
    .length = len * 8,
    .tx_buffer = tx,
    .rx_buffer = rx
  };

  ads1299_spi_lock();
  ESP_ERROR_CHECK(spi_device_transmit(ads_spi, &t));
  ads1299_spi_unlock();
}

static void ads1299_cmd(uint8_t cmd) {
  ads1299_spi_txrx(&cmd, NULL, 1);
  vTaskDelay(pdMS_TO_TICKS(4));
}

static void ads1299_write_reg(uint8_t reg, uint8_t value) {
  uint8_t tx[3] = {
    ADS1299_CMD_WREG | reg,
    0x00,
    value
  };

  ads1299_spi_txrx(tx, NULL, sizeof(tx));
  vTaskDelay(pdMS_TO_TICKS(4));
}

static uint8_t ads1299_read_register(uint8_t reg) {
  uint8_t tx[3] = {
    ADS1299_CMD_RREG | reg,
    0x00,
    0x00
  };

  uint8_t rx[3] = {0};

  ads1299_spi_txrx(tx, rx, sizeof(tx));

  vTaskDelay(pdMS_TO_TICKS(4));

  return rx[2];
}

static void IRAM_ATTR ads1299_drdy_isr_handler(void *arg) {
  ads1299_drdy_callback();
}

void ads1299_init(uint8_t pin_mosi,
    uint8_t pin_miso,
    uint8_t pin_sck,
    uint8_t pin_cs,
    uint8_t pin_drdy,
    uint8_t pin_start,
    void (*drdy_callback)(void)) {
    ads1299_drdy_pin = (gpio_num_t)pin_drdy;
    ads1299_drdy_callback = drdy_callback;

    gpio_config_t config_start = {0};
    config_start.mode = GPIO_MODE_OUTPUT;
    config_start.pin_bit_mask = 1ULL << pin_start;
    gpio_config(&config_start);

    ads1299_start_pin = (gpio_num_t)pin_start;
    gpio_set_level(ads1299_start_pin, 1);

    ads1299_spi_mutex = xSemaphoreCreateMutex();
    ESP_ERROR_CHECK(ads1299_spi_mutex == NULL ? ESP_ERR_NO_MEM : ESP_OK);
    
    spi_bus_config_t buscfg = {
        .mosi_io_num = pin_mosi,
        .miso_io_num = pin_miso,
        .sclk_io_num = pin_sck,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = ADS1299_FRAME_SIZE
    };

    spi_device_interface_config_t devcfg = {
        .clock_speed_hz = ADS1299_SPI_FREQ_HZ,
        .mode = 1,
        .spics_io_num = pin_cs,
        .queue_size = 1
    };

    ESP_ERROR_CHECK(
        spi_bus_initialize(
            ADS1299_SPI_HOST,
            &buscfg,
            SPI_DMA_CH_AUTO
        )
    );

    ESP_ERROR_CHECK(
        spi_bus_add_device(
            ADS1299_SPI_HOST,
            &devcfg,
            &ads_spi
        )
    );

    if (ads1299_drdy_callback != NULL) {
        gpio_config_t drdy_conf = {
            .pin_bit_mask = 1ULL << ads1299_drdy_pin,
            .mode = GPIO_MODE_INPUT,
            .pull_up_en = GPIO_PULLUP_DISABLE,
            .pull_down_en = GPIO_PULLDOWN_DISABLE,

            /*
             * ADS1299 DRDY is active low.
             * Interrupt on falling edge.
             */
            .intr_type = GPIO_INTR_NEGEDGE,
        };

        ESP_ERROR_CHECK(gpio_config(&drdy_conf));

        ESP_ERROR_CHECK(
            gpio_isr_handler_add(
                ads1299_drdy_pin,
                ads1299_drdy_isr_handler,
                NULL
            )
        );
    }

    vTaskDelay(pdMS_TO_TICKS(100));

    ads1299_cmd(ADS1299_CMD_RESET);
    vTaskDelay(pdMS_TO_TICKS(20));

    ads1299_cmd(ADS1299_CMD_SDATAC);
    vTaskDelay(pdMS_TO_TICKS(5));

    uint8_t id_reg = ads1299_read_register(ADS1299_REG_ID);

    if ((id_reg & 0b00011100) == 0b00011100) {
        char n_channels =
            ((id_reg & 0b11) == 0b10) ? '8' :
            ((id_reg & 0b11) == 0b01) ? '6' :
                                        '4' ;

        ESP_LOGI(TAG, "Found ADS1299 with %c channels", n_channels);
    } else {
      ESP_LOGE(TAG,
            "ADS1299 not found, ID register = 0x%02X",
            id_reg
        );
    }
}

void ads1299_send_config(const ads1299_config_t* conf) {
  if (conf == NULL) {
    return;
  }
  
  ads1299_cmd(ADS1299_CMD_SDATAC);

  // CONFIG1:
  ads1299_write_reg(ADS1299_REG_CONFIG1, 0x90 | conf->sample_rate);

  // CONFIG2:
  ads1299_write_reg(ADS1299_REG_CONFIG2, 0xD0);

  // CONFIG3:
  //  bit7 PD_REFBUF     = 1 internal reference buffer on
  //  bit6:5             = 11 reserved
  //  bit3 BIASREF_INT   = 1 bias reference = (AVDD+AVSS)/2 generated internally
  //                         (BIASREF pin is not connected on the board)
  //  bit2 PD_BIAS       = 1 bias buffer on -> drives BIAS_ELEC (J1 pin 18)
  ads1299_write_reg(ADS1299_REG_CONFIG3, 0xEC);

  // Bias sensing: derive the common mode from every channel that is measuring
  // an electrode. With common reference (SRB1) all negative inputs are the same
  // node, so only the positive inputs are sensed.
  uint8_t bias_mask = 0;
  for (int i = 0; i < NUM_ELECTRODES; i++) {
    if (conf->electrodes[i] == ADS1299_CONFIG_MODE_NORMAL) {
      bias_mask |= (1 << i);
    }
  }
  ads1299_write_reg(ADS1299_REG_BIAS_SENSP, bias_mask);
  ads1299_write_reg(ADS1299_REG_BIAS_SENSN, conf->comm_ref ? 0x00 : bias_mask);

  for (int i = 0; i < NUM_ELECTRODES; i++) {
    uint8_t ch_reg = ADS1299_REG_CH1SET + i;

    if (conf->electrodes[i] != ADS1299_CONFIG_MODE_PWRDWN) {
      // Enabled channel:
      uint8_t ch_val = (conf->gains[i] << 4) | conf->electrodes[i];
      ads1299_write_reg(ch_reg, ch_val);
    } else {
      // Disabled channel:
      ads1299_write_reg(ch_reg, 0xE1); // power down channel, input shorted.
    }
  }

  // Enable/Disable SRB1 common reference routing.
  ads1299_write_reg(ADS1299_REG_MISC1, conf->comm_ref ? 0x20 : 0x00);

  // Lead-off detection.
  //  LOFF = 0x00: comparator threshold 95 % / 5 %, 6 nA current, DC.
  //  6 nA through a ~1 MOhm dry contact is only a few mV of DC offset, far
  //  below the +-187 mV range at gain 24, and the comparator trips when an
  //  open input is pulled to the rail.
  //  With common reference the negative side is not sensed: on this board the
  //  REF electrode reaches SRB1 through the U4 buffer, and the N-side
  //  comparator reported REF off even with every electrode shorted together
  //  (tested 2026-11-20), so its flag is meaningless. A detached REF shows up
  //  instead as every active channel saturating at once.
  uint8_t loff_sensp = 0, loff_sensn = 0;
  if (conf->lead_off) {
    loff_sensp = bias_mask;
    loff_sensn = conf->comm_ref ? 0x00 : bias_mask;
  }
  ads1299_write_reg(ADS1299_REG_LOFF, 0x00);
  ads1299_write_reg(ADS1299_REG_LOFF_FLIP, 0x00);
  ads1299_write_reg(ADS1299_REG_LOFF_SENSP, loff_sensp);
  ads1299_write_reg(ADS1299_REG_LOFF_SENSN, loff_sensn);
  //  CONFIG4 bit1 PD_LOFF_COMP: lead-off comparators on.
  ads1299_write_reg(ADS1299_REG_CONFIG4, conf->lead_off ? 0x02 : 0x00);

  ESP_LOGI(TAG, "CONFIG1 = 0x%02X", ads1299_read_register(ADS1299_REG_CONFIG1));
  ESP_LOGI(TAG, "CONFIG2 = 0x%02X", ads1299_read_register(ADS1299_REG_CONFIG2));
  ESP_LOGI(TAG, "CONFIG3 = 0x%02X", ads1299_read_register(ADS1299_REG_CONFIG3));
  ESP_LOGI(TAG, "MISC1   = 0x%02X", ads1299_read_register(ADS1299_REG_MISC1));
  ESP_LOGI(TAG, "BIAS_SENSP = 0x%02X", ads1299_read_register(ADS1299_REG_BIAS_SENSP));
  ESP_LOGI(TAG, "BIAS_SENSN = 0x%02X", ads1299_read_register(ADS1299_REG_BIAS_SENSN));
  ESP_LOGI(TAG, "CH1SET  = 0x%02X", ads1299_read_register(ADS1299_REG_CH1SET));
  ESP_LOGI(TAG, "LOFF_SENSP = 0x%02X", ads1299_read_register(ADS1299_REG_LOFF_SENSP));
  ESP_LOGI(TAG, "LOFF_SENSN = 0x%02X", ads1299_read_register(ADS1299_REG_LOFF_SENSN));
  ESP_LOGI(TAG, "CONFIG4 = 0x%02X", ads1299_read_register(ADS1299_REG_CONFIG4));
}

void ads1299_start(void) {
  ads1299_cmd(ADS1299_CMD_SDATAC);
  ads1299_cmd(ADS1299_CMD_START);
  /* gpio_set_level(ads1299_start_pin, 1); */
  ads1299_cmd(ADS1299_CMD_RDATAC);
}

void ads1299_stop(void) {
  ads1299_cmd(ADS1299_CMD_SDATAC);
  /* gpio_set_level(ads1299_start_pin, 0); */
  ads1299_cmd(ADS1299_CMD_STOP);
}

void ads1299_read(ads1299_data_t *data) {
  if (data == NULL) {
    return;
  }

  uint8_t tx[ADS1299_FRAME_SIZE] = {0};
  uint8_t raw[ADS1299_FRAME_SIZE] = {0};
    
  ads1299_spi_txrx(tx, raw, ADS1299_FRAME_SIZE);

  /*
   * Status bytes
   */
  data->status[0] = raw[0];
  data->status[1] = raw[1];
  data->status[2] = raw[2];

  /*
   * Status word: 1100 | LOFF_STATP[7:0] | LOFF_STATN[7:0] | GPIO[3:0]
   */
  uint32_t status = ((uint32_t)raw[0] << 16) | ((uint32_t)raw[1] << 8) | raw[2];
  data->loff_p = (status >> 12) & 0xFF;
  data->loff_n = (status >> 4) & 0xFF;

  /*
   * ADS1299 channels:
   * signed 24-bit big-endian
   */
  for (uint8_t i = 0; i < 8; i++) {
    uint32_t idx = 3 + (i * 3);

    int32_t value =
      ((uint32_t)raw[idx] << 16) |
      ((uint32_t)raw[idx + 1] << 8)  |
      ((uint32_t)raw[idx + 2]);
   
    /*
     * Sign extension:
     * 24-bit -> 32-bit
     */
    if (value & 0x00800000) {
      value |= 0xFF000000;
    }

    data->channel[i] = value;
  }
}

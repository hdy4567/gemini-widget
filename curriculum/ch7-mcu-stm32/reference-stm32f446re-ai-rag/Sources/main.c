/**
 * @file main.c
 * @brief NUCLEO-F446RE Button-LED-USART2 Interactive Controller
 * @author Autonomous Hardware Agent
 */

#include <stdbool.h>
#include <stdint.h>

/* ========================================================================= */
/* Hardware Register Definitions derived from STM32F446 CMSIS-SVD            */
/* ========================================================================= */

#define PERIPH_BASE (0x40000000UL)
#define AHB1PERIPH_BASE (PERIPH_BASE + 0x00020000UL)
#define APB1PERIPH_BASE (PERIPH_BASE + 0x00000000UL)

/* RCC Registers */
#define RCC_BASE (AHB1PERIPH_BASE + 0x3800UL)
#define RCC_AHB1ENR (*(volatile uint32_t *)(RCC_BASE + 0x30UL))
#define RCC_APB1ENR (*(volatile uint32_t *)(RCC_BASE + 0x40UL))

/* GPIOA Registers (PA5 = Green LED, PA2 = USART2_TX) */
#define GPIOA_BASE (AHB1PERIPH_BASE + 0x0000UL)
#define GPIOA_MODER (*(volatile uint32_t *)(GPIOA_BASE + 0x00UL))
#define GPIOA_AFRL (*(volatile uint32_t *)(GPIOA_BASE + 0x20UL))
#define GPIOA_BSRR (*(volatile uint32_t *)(GPIOA_BASE + 0x18UL))

/* GPIOC Registers (PC13 = Blue User Button) */
#define GPIOC_BASE (AHB1PERIPH_BASE + 0x0800UL)
#define GPIOC_MODER (*(volatile uint32_t *)(GPIOC_BASE + 0x00UL))
#define GPIOC_PUPDR (*(volatile uint32_t *)(GPIOC_BASE + 0x0CUL))
#define GPIOC_IDR (*(volatile uint32_t *)(GPIOC_BASE + 0x10UL))

/* USART2 Registers (VCP on ST-Link -> COM9) */
#define USART2_BASE (APB1PERIPH_BASE + 0x4400UL)
#define USART2_SR (*(volatile uint32_t *)(USART2_BASE + 0x00UL))
#define USART2_DR (*(volatile uint32_t *)(USART2_BASE + 0x04UL))
#define USART2_BRR (*(volatile uint32_t *)(USART2_BASE + 0x08UL))
#define USART2_CR1 (*(volatile uint32_t *)(USART2_BASE + 0x0CUL))

/* Bitfield Definitions */
#define RCC_GPIOAEN (1UL << 0)
#define RCC_GPIOCEN (1UL << 2)
#define RCC_USART2EN (1UL << 17)

#define USART_SR_TXE (1UL << 7)
#define USART_CR1_UE (1UL << 13)
#define USART_CR1_TE (1UL << 3)

/* ========================================================================= */
/* Function Prototypes                                                       */
/* ========================================================================= */

static void initHardwarePeripherals(void);
static void sendUartChar(char ch);
static void printUartString(const char *str);
static void simpleDelayMs(uint32_t ms);

/* ========================================================================= */
/* Main Application Entry Point                                              */
/* ========================================================================= */

int main(void) {
  /**
   * @reason Initialize RCC clock gating, GPIO modes, and USART2 baudrate.
   */
  initHardwarePeripherals();

  /**
   * @reason Send startup banner over COM9 Virtual COM Port.
   */
  printUartString("\r\n==========================================\r\n");
  printUartString(" NUCLEO-F446RE Autonomous Firmware Online\r\n");
  printUartString(" [B1 Button: PC13 | LED: PA5 | VCP: COM9]\r\n");
  printUartString("==========================================\r\n");

  bool wasButtonPressed = false;

  while (1) {
    /**
     * @reason PC13 button is Active LOW (0 when pressed, 1 when released).
     */
    bool isCurrentlyPressed = ((GPIOC_IDR & (1UL << 13)) == 0);

    if (isCurrentlyPressed) {
      /**
       * @reason Turn on Green LED (PA5 high).
       */
      GPIOA_BSRR = (1UL << 5);

      /**
       * @reason Transmit event notification on state transition edge.
       */
      if (!wasButtonPressed) {
        printUartString("[Button Pressed!] -> LED ON\r\n");
        wasButtonPressed = true;
        simpleDelayMs(50); /* Debounce */
      }
    } else {
      /**
       * @reason Turn off Green LED (PA5 reset).
       */
      GPIOA_BSRR = (1UL << (5 + 16));

      if (wasButtonPressed) {
        printUartString("[Button Released] -> LED OFF\r\n");
        wasButtonPressed = false;
        simpleDelayMs(50); /* Debounce */
      }
    }
  }
}

/* ========================================================================= */
/* Hardware Initialization Helper Functions                                  */
/* ========================================================================= */

/**
 * @brief Configures clocks, GPIOs and USART2 for NUCLEO-F446RE.
 */
static void initHardwarePeripherals(void) {
  /**
   * @reason Enable peripheral clocks on AHB1 and APB1 bus before touching
   * registers.
   */
  RCC_AHB1ENR |= (RCC_GPIOAEN | RCC_GPIOCEN);
  RCC_APB1ENR |= RCC_USART2EN;

  /**
   * @reason PA5 (Green LED): Configure as General Purpose Output (MODER5 = 01).
   */
  GPIOA_MODER &= ~(3UL << (5 * 2));
  GPIOA_MODER |= (1UL << (5 * 2));

  /**
   * @reason PA2 (USART2_TX): Configure as Alternate Function (MODER2 = 10).
   */
  GPIOA_MODER &= ~(3UL << (2 * 2));
  GPIOA_MODER |= (2UL << (2 * 2));

  /**
   * @reason PA2 Alternate Function AF7 (AFRL bit 8..11 = 0111).
   */
  GPIOA_AFRL &= ~(0xFUL << (2 * 4));
  GPIOA_AFRL |= (7UL << (2 * 4));

  /**
   * @reason PC13 (Blue Button): Configure as Input (MODER13 = 00) with Pull-up
   * (PUPDR13 = 01).
   */
  GPIOC_MODER &= ~(3UL << (13 * 2));
  GPIOC_PUPDR &= ~(3UL << (13 * 2));
  GPIOC_PUPDR |= (1UL << (13 * 2));

  /**
   * @reason Default HSI clock is 16MHz. APB1 frequency = 16MHz.
   *         Baudrate 115200: 16,000,000 / (16 * 115200) = 8.6805.
   *         Mantissa = 8, Fraction = 11 (0x0B) => BRR = 0x8B.
   */
  USART2_BRR = 0x8B;

  /**
   * @reason Enable USART2 Transmitter (TE) and USART Module (UE).
   */
  USART2_CR1 = (USART_CR1_UE | USART_CR1_TE);
}

/**
 * @brief Sends a single byte over USART2 blocking until TXE is empty.
 */
static void sendUartChar(char ch) {
  while (!(USART2_SR & USART_SR_TXE)) {
    /* Wait until transmit data register is empty */
  }
  USART2_DR = (uint32_t)ch;
}

/**
 * @brief Sends a null-terminated string over USART2.
 */
static void printUartString(const char *str) {
  while (*str) {
    sendUartChar(*str++);
  }
}

/**
 * @brief Simple busy-wait delay for debounce.
 */
static void simpleDelayMs(uint32_t ms) {
  for (uint32_t i = 0; i < ms * 2000; i++) {
    __asm__ volatile("nop");
  }
}

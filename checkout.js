function processPayment() {

    const payment =
        document.querySelector(
            'input[name="payment"]:checked'
        );

    if (!payment) {

        alert(
            "Please select a payment method"
        );

        return;
    }

    document.getElementById(
        "payment-message"
    ).innerText =
        `Payment Successful via ${payment.value} ✅`;

    localStorage.setItem(
        "lastPaymentMethod",
        payment.value
    );

    setTimeout(() => {

        window.location.href =
            "success.html";

    }, 1500);
}
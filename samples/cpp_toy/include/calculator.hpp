#pragma once

namespace lightdocbot::samples {

/// Adds two floating point numbers.
double add(double left, double right);

/// Divides numerator by denominator.
/// @throws std::invalid_argument when denominator is zero.
double divide(double numerator, double denominator);

/**
 * Stateful calculator that tracks an accumulator.
 */
class Calculator {
public:
    /// Construct with an optional starting value.
    explicit Calculator(double initial = 0.0);

    /// Current accumulator value.
    double value() const;

    /// Add amount to the accumulator and return the new value.
    double add(double amount);

    /// Reset the accumulator to zero.
    void reset();

private:
    double value_;
};

}  // namespace lightdocbot::samples

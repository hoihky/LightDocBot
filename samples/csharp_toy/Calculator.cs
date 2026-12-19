namespace LightDocBot.Samples.CSharp;

/// <summary>
/// Tiny arithmetic helper used as a C# sample for LightDocBot.
/// </summary>
public static class MathOps
{
    /// <summary>
    /// Adds two integers.
    /// </summary>
    public static int Add(int left, int right)
    {
        return left + right;
    }

    /// <summary>
    /// Divides two doubles.
    /// </summary>
    /// <exception cref="System.DivideByZeroException">Thrown when denominator is zero.</exception>
    public static double Divide(double numerator, double denominator)
    {
        if (denominator == 0)
        {
            throw new System.DivideByZeroException();
        }

        return numerator / denominator;
    }
}

/// <summary>
/// Stateful calculator that tracks an accumulator.
/// </summary>
public class Calculator
{
    private double _value;

    /// <summary>
    /// Creates a calculator with an optional starting value.
    /// </summary>
    public Calculator(double initial = 0.0)
    {
        _value = initial;
    }

    /// <summary>
    /// Current accumulator value.
    /// </summary>
    public double Value => _value;

    /// <summary>
    /// Adds amount to the accumulator.
    /// </summary>
    public double Add(double amount)
    {
        _value = MathOps.Add((int)_value, (int)amount);
        return _value;
    }

    /// <summary>
    /// Resets the accumulator to zero.
    /// </summary>
    public void Reset()
    {
        _value = 0.0;
    }
}

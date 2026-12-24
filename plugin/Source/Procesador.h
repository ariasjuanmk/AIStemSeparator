#pragma once
#include "Motor.h"

/** Deja pasar el audio de la pista, puede grabarlo mientras el DAW reproduce y pre-escucha los stems. */
class Procesador : public juce::AudioProcessor
{
public:
    Procesador();
    ~Procesador() override;

    void prepareToPlay (double, int) override;
    void releaseResources() override                    { previa.releaseResources(); }
    bool isBusesLayoutSupported (const BusesLayout&) const override;
    void processBlock (juce::AudioBuffer<float>&, juce::MidiBuffer&) override;

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override                     { return true; }
    const juce::String getName() const override         { return JucePlugin_Name; }
    bool acceptsMidi() const override                   { return false; }
    bool producesMidi() const override                  { return false; }
    double getTailLengthSeconds() const override        { return 0; }
    int getNumPrograms() override                       { return 1; }
    int getCurrentProgram() override                    { return 0; }
    void setCurrentProgram (int) override               {}
    const juce::String getProgramName (int) override    { return {}; }
    void changeProgramName (int, const juce::String&) override {}
    void getStateInformation (juce::MemoryBlock&) override;
    void setStateInformation (const void*, int) override;

    // Grabación: se arma y captura solo mientras el DAW reproduce
    enum class Grabacion { apagada, armada, grabando };
    void armar();
    void detenerGrabacion();
    void revisarGrabacion();                            // la llama la ventana, desde el hilo de mensajes
    Grabacion grabacion() const                         { return estadoGrabacion.load(); }
    double segundosGrabados() const                     { return frecuencia > 0 ? muestras.load() / frecuencia : 0; }

    // Escucha previa de un stem
    void escuchar (const juce::File&);
    void callar();
    juce::File sonando() const                          { return previa.isPlaying() ? archivoPrevia : juce::File(); }

    Motor motor;
    juce::File entrada;
    juce::StringArray elegidos { "voces", "bateria", "bajo", "guitarras", "piano", "otros" };
    juce::String calidad { "normal" };

private:
    using Escritor = juce::AudioFormatWriter::ThreadedWriter;
    juce::TimeSliceThread hiloDisco { "Disco" };
    std::unique_ptr<Escritor> escritor;
    juce::SpinLock candadoEscritor;
    std::atomic<Grabacion> estadoGrabacion { Grabacion::apagada };
    std::atomic<bool> terminoSolo { false };
    std::atomic<juce::int64> muestras { 0 };
    juce::File archivoGrabado;
    double frecuencia = 0;

    juce::AudioFormatManager formatos;
    std::unique_ptr<juce::AudioFormatReaderSource> lector;
    juce::AudioTransportSource previa;
    juce::AudioBuffer<float> mezclaPrevia;
    juce::File archivoPrevia;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (Procesador)
};

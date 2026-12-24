#pragma once
#include "Procesador.h"

class Estilo : public juce::LookAndFeel_V4
{
public:
    Estilo();
    juce::Font getTextButtonFont (juce::TextButton&, int) override   { return juce::Font (15.0f); }
    juce::Font getComboBoxFont (juce::ComboBox&) override            { return juce::Font (15.0f); }
    void drawButtonBackground (juce::Graphics&, juce::Button&, const juce::Colour&, bool, bool) override;
};

class Ventana : public juce::AudioProcessorEditor,
                public juce::FileDragAndDropTarget,
                public juce::DragAndDropContainer,
                private juce::Timer
{
public:
    explicit Ventana (Procesador&);
    ~Ventana() override;
    void paint (juce::Graphics&) override;
    void resized() override;
    bool isInterestedInFileDrag (const juce::StringArray&) override;
    void fileDragEnter (const juce::StringArray&, int, int) override    { encima = true; repaint(); }
    void fileDragExit (const juce::StringArray&) override               { encima = false; repaint(); }
    void filesDropped (const juce::StringArray&, int, int) override;

private:
    class Tarjetas;
    class Pistas;
    void timerCallback() override;
    void elegir (const juce::File&);
    void mostrarResultados (bool);
    void actualizar();

    Procesador& p;
    Estilo estilo;
    bool encima = false, enResultados = false;
    double avance = 0;
    juce::Rectangle<int> zona;
    juce::Label titulo, conexion, archivo, mensaje;
    juce::TextButton abrirArchivo { "Elegir archivo" }, grabar, encender, separar, cambiarVista, cancelar { "Cancelar" }, carpeta { "Abrir carpeta" };
    juce::ComboBox calidad;
    juce::ProgressBar barra { avance };
    juce::Viewport visorTarjetas, visorPistas;
    std::unique_ptr<Tarjetas> tarjetas;
    std::unique_ptr<Pistas> pistas;
    std::unique_ptr<juce::FileChooser> selector;
};
